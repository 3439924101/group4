from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd


POST_COLUMNS = [
    "微博ID", "用户ID", "用户昵称", "微博正文", "发布时间", "发布位置", "点赞数", "评论数",
    "转发数", "关联词标签", "原始链接", "采集时间", "源关键词",
]


def parse_args() -> argparse.Namespace:
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description="构建海南民族文化微博研究对象表")
    parser.add_argument(
        "--input-dir",
        type=Path,
        default=root / "海自数据采集" / "微博采集结果",
    )
    parser.add_argument(
        "--rules",
        type=Path,
        default=root / "config" / "weibo_topic_rules.json",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=root / "outputs" / "research_object_tables" / "processed_data",
    )
    return parser.parse_args()


def clean_text_series(series: pd.Series) -> pd.Series:
    return series.fillna("").astype(str).str.strip()


def clean_id_series(series: pd.Series) -> pd.Series:
    return clean_text_series(series).str.replace(r"\.0$", "", regex=True)


def first_non_empty(values: pd.Series) -> str:
    for value in values:
        if value:
            return value
    return ""


def longest_non_empty(values: pd.Series) -> str:
    candidates = [value for value in values if value]
    return max(candidates, key=len) if candidates else ""


def join_unique(values: pd.Series, limit: int | None = None) -> str:
    items: list[str] = []
    seen: set[str] = set()
    for value in values:
        for item in str(value).split("|"):
            item = item.strip()
            if item and item not in seen:
                seen.add(item)
                items.append(item)
    text = "|".join(items)
    return text[:limit] if limit else text


def mode_non_empty(values: pd.Series, fallback: str = "") -> str:
    items = [value for value in values if value]
    return Counter(items).most_common(1)[0][0] if items else fallback


def pick_auth(values: pd.Series) -> str:
    items = [value for value in values if value and value != "/"]
    return Counter(items).most_common(1)[0][0] if items else "/"


def escaped_pattern(terms: list[str]) -> str:
    return "|".join(re.escape(term) for term in sorted(terms, key=len, reverse=True))


def matching_terms(text: str, terms: list[str]) -> str:
    return "|".join(term for term in terms if term in text)


def classify_account(nickname: str, auth: str, bio: str) -> str:
    text = f"{nickname} {auth} {bio}"
    if re.search(r"日报|晚报|电视|广播|新闻网|融媒体|发布|政府|委员会|文旅|旅游和文化|博物馆|官方", text):
        return "媒体/政府/文化机构"
    if re.search(r"旅游博主|旅行|旅游达人|摄影博主|摄影师", text):
        return "旅游内容创作者"
    if re.search(r"美食博主|美食达人|餐饮", text):
        return "美食生活创作者"
    if re.search(r"娱乐博主|明星|粉丝团|后援会", text):
        return "娱乐兴趣账号"
    if auth and auth != "/":
        return "其他认证账号"
    return "普通未认证用户"


def build_posts(input_dir: Path, rules: dict) -> tuple[pd.DataFrame, dict]:
    source = input_dir / "all_weibo_post.csv"
    raw = pd.read_csv(source, encoding="utf-8-sig", dtype=str, usecols=POST_COLUMNS, low_memory=False)
    for column in POST_COLUMNS:
        raw[column] = clean_text_series(raw[column])
    raw["微博ID"] = clean_id_series(raw["微博ID"])
    raw["用户ID"] = clean_id_series(raw["用户ID"])
    raw = raw[(raw["微博ID"] != "") & (raw["用户ID"] != "")].copy()

    raw["_正文长度"] = raw["微博正文"].str.len()
    best = raw.sort_values(["微博ID", "_正文长度"]).drop_duplicates("微博ID", keep="last").copy()
    keyword_map = raw.groupby("微博ID")["源关键词"].agg(join_unique)
    tag_map = raw.groupby("微博ID")["关联词标签"].agg(join_unique)
    source_rows = raw.groupby("微博ID").size()
    best["源关键词"] = best["微博ID"].map(keyword_map).fillna("")
    best["关联词标签"] = best["微博ID"].map(tag_map).fillna("")
    best["重复采集行数"] = best["微博ID"].map(source_rows).fillna(1).astype(int)
    best.drop(columns=["_正文长度"], inplace=True)

    text = best["微博正文"]
    source_context = best["源关键词"] + " " + best["关联词标签"]
    combined = source_context + " " + text

    geo_terms = rules["geography_terms"]
    ethnic_terms = rules["ethnicity_terms"]
    culture_terms = rules["culture_terms"]
    candidate_terms = rules["candidate_terms"]

    geo = text.str.contains(escaped_pattern(geo_terms), regex=True, na=False)
    ethnic_semantic_text = text.str.replace(
        r"(?:保亭|陵水|琼中|乐东|白沙|昌江)?(?:黎族苗族|黎族|苗族)自治(?:县|州|区)",
        "",
        regex=True,
    )
    ethnic = ethnic_semantic_text.str.contains(escaped_pattern(ethnic_terms), regex=True, na=False)
    culture = text.str.contains(escaped_pattern(culture_terms), regex=True, na=False)
    candidate_in_text = text.str.contains(escaped_pattern(candidate_terms), regex=True, na=False)
    candidate_in_source = source_context.str.contains(escaped_pattern(candidate_terms), regex=True, na=False)

    strong = pd.Series(False, index=best.index)
    strong_evidence = pd.Series("", index=best.index, dtype=object)
    for item in rules["strong_patterns"]:
        matched = text.str.contains(item["regex"], regex=True, na=False)
        strong |= matched
        strong_evidence = strong_evidence.mask(matched & strong_evidence.eq(""), item["label"])

    source_anchor = text.str.contains(rules.get("source_context_anchor_regex", r"\b\B"), regex=True, na=False)
    for item in rules.get("source_strong_patterns", []):
        matched = source_context.str.contains(item["regex"], regex=True, na=False) & source_anchor
        strong |= matched
        strong_evidence = strong_evidence.mask(matched & strong_evidence.eq(""), item["label"])

    negative = pd.Series(False, index=best.index)
    negative_evidence = pd.Series("", index=best.index, dtype=object)
    for item in rules.get("negative_patterns", []):
        matched = text.str.contains(item["regex"], regex=True, na=False)
        negative |= matched
        negative_evidence = negative_evidence.mask(matched & negative_evidence.eq(""), item["label"])

    strong &= ~negative
    combination = geo & ethnic & culture & ~negative
    candidate = candidate_in_text | candidate_in_source
    best = best[candidate].copy()
    strong = strong.loc[best.index]
    combination = combination.loc[best.index]
    geo = geo.loc[best.index]
    ethnic = ethnic.loc[best.index]
    culture = culture.loc[best.index]
    candidate_in_text = candidate_in_text.loc[best.index]
    candidate_in_source = candidate_in_source.loc[best.index]
    strong_evidence = strong_evidence.loc[best.index]
    negative = negative.loc[best.index]
    negative_evidence = negative_evidence.loc[best.index]

    best["筛选状态"] = np.select(
        [negative, strong, combination],
        ["待人工复核", "自动保留-强关联", "自动保留-组合条件"],
        default="待人工复核",
    )
    best["筛选原因"] = np.select(
        [negative, strong, combination],
        ["命中负向歧义规则，降级为待复核", "正文或采集来源命中明确的海南民族文化短语", "正文同时具备海南地域、民族对象和文化旅游证据"],
        default="只命中宽泛或歧义词，正文证据不足",
    )
    best["强关联证据"] = strong_evidence
    best["负向证据"] = negative_evidence
    best["地域证据"] = [matching_terms(value, geo_terms) for value in text.loc[best.index]]
    best["民族证据"] = [matching_terms(value, ethnic_terms) for value in ethnic_semantic_text.loc[best.index]]
    best["文化证据"] = [matching_terms(value, culture_terms) for value in text.loc[best.index]]
    best["正文命中候选词"] = candidate_in_text.astype(int)
    best["来源命中候选词"] = candidate_in_source.astype(int)
    best["筛选得分"] = (
        strong.astype(int) * 3
        + geo.astype(int)
        + ethnic.astype(int)
        + culture.astype(int)
        + candidate_in_text.astype(int)
        + candidate_in_source.astype(int)
        - negative.astype(int) * 3
    )

    category_names = list(rules["categories"])
    category_flags: dict[str, pd.Series] = {}
    for category, terms in rules["categories"].items():
        category_flags[category] = combined.loc[best.index].str.contains(escaped_pattern(terms), regex=True, na=False)
        best[f"类别_{category}"] = category_flags[category].astype(int)
    best["主题类别"] = [
        "|".join(category for category in category_names if category_flags[category].loc[index]) or "其他民族文化"
        for index in best.index
    ]
    best["人工复核结论"] = ""
    best["发布时间"] = pd.to_datetime(best["发布时间"], errors="coerce")
    for column in ["点赞数", "评论数", "转发数"]:
        best[column] = pd.to_numeric(best[column], errors="coerce").fillna(0).astype("int64")

    best.sort_values(["筛选状态", "筛选得分", "发布时间"], ascending=[True, False, False], inplace=True)
    stats = {
        "原始采集行数": int(len(raw)),
        "去重后微博数": int(raw["微博ID"].nunique()),
        "候选微博数": int(len(best)),
        "自动保留微博数": int(best["筛选状态"].str.startswith("自动保留").sum()),
        "待人工复核微博数": int(best["筛选状态"].eq("待人工复核").sum()),
        "负向规则降级微博数": int(negative.sum()),
        "扩展规则自动保留微博数": int(best["强关联证据"].str.startswith(("扩展-", "来源扩展-")).sum()),
    }
    return best, stats


def build_profiles(input_dir: Path) -> pd.DataFrame:
    columns = ["用户ID", "用户昵称", "粉丝数", "关注数", "微博数", "IP", "微博认证", "简介", "关键词"]
    raw = pd.read_csv(input_dir / "wb_user_info_new.csv", encoding="utf-8-sig", dtype=str, usecols=columns, low_memory=False)
    for column in columns:
        raw[column] = clean_text_series(raw[column])
    raw["用户ID"] = clean_id_series(raw["用户ID"])
    raw = raw[raw["用户ID"] != ""].copy()
    for column in ["粉丝数", "关注数", "微博数"]:
        raw[column] = pd.to_numeric(raw[column].str.replace(",", "", regex=False), errors="coerce").fillna(0)

    profile = raw.groupby("用户ID", as_index=False).agg(
        属性表昵称=("用户昵称", mode_non_empty),
        粉丝数=("粉丝数", "max"),
        关注数=("关注数", "max"),
        微博数=("微博数", "max"),
        IP=("IP", mode_non_empty),
        微博认证=("微博认证", pick_auth),
        简介=("简介", longest_non_empty),
        属性关键词=("关键词", lambda values: join_unique(values, 1000)),
        属性记录数=("用户ID", "size"),
    )
    for column in ["粉丝数", "关注数", "微博数"]:
        profile[column] = profile[column].round().astype("int64")
    profile["认证状态"] = np.where(profile["微博认证"].isin(["", "/"]), "未认证", "已认证")
    profile["IP海南标记"] = profile["IP"].str.startswith("海南").astype(int)
    profile["账号类型"] = [
        classify_account(nickname, auth, bio)
        for nickname, auth, bio in zip(profile["属性表昵称"], profile["微博认证"], profile["简介"])
    ]
    return profile


def build_relations(input_dir: Path, candidate_users: set[str]) -> pd.DataFrame:
    relevant_chunks: list[pd.DataFrame] = []
    for chunk in pd.read_csv(
        input_dir / "user_relations.csv",
        encoding="utf-8-sig",
        dtype=str,
        usecols=["用户ID_1", "关系类型", "用户ID_2", "互动强度"],
        chunksize=400_000,
        low_memory=False,
    ):
        chunk["用户ID_1"] = clean_id_series(chunk["用户ID_1"])
        chunk["用户ID_2"] = clean_id_series(chunk["用户ID_2"])
        chunk = chunk[
            chunk["用户ID_1"].isin(candidate_users)
            & chunk["用户ID_2"].ne("")
            & chunk["用户ID_1"].ne(chunk["用户ID_2"])
        ].copy()
        if chunk.empty:
            continue
        chunk["互动强度"] = pd.to_numeric(chunk["互动强度"], errors="coerce").fillna(1).clip(lower=1)
        relevant_chunks.append(chunk)

    if not relevant_chunks:
        return pd.DataFrame({"用户ID": sorted(candidate_users)})

    relations = pd.concat(relevant_chunks, ignore_index=True)
    relations["核心对象标记"] = relations["用户ID_2"].isin(candidate_users).astype(int)
    relations["点赞记录"] = relations["关系类型"].eq("点赞").astype(int)
    relations["评论记录"] = relations["关系类型"].eq("评论").astype(int)
    relations["转发记录"] = relations["关系类型"].eq("转发").astype(int)
    relations["互动加权值"] = relations["互动强度"] * relations["关系类型"].map({"点赞": 1, "评论": 2, "转发": 3}).fillna(1)

    outgoing = relations.groupby("用户ID_1", as_index=False).agg(
        互动记录数=("用户ID_2", "size"),
        互动对象数=("用户ID_2", "nunique"),
        互动强度总和=("互动强度", "sum"),
        加权互动总和=("互动加权值", "sum"),
        点赞记录数=("点赞记录", "sum"),
        评论记录数=("评论记录", "sum"),
        转发记录数=("转发记录", "sum"),
        核心用户关系记录数=("核心对象标记", "sum"),
    ).rename(columns={"用户ID_1": "用户ID"})
    core_targets = (
        relations[relations["核心对象标记"].eq(1)]
        .groupby("用户ID_1")["用户ID_2"]
        .nunique()
        .rename("核心互动对象数")
    )
    outgoing = outgoing.merge(core_targets, left_on="用户ID", right_index=True, how="left")

    incoming = (
        relations[relations["用户ID_2"].isin(candidate_users)]
        .groupby("用户ID_2", as_index=False)
        .agg(
            被核心用户互动记录数=("用户ID_1", "size"),
            核心互动来源数=("用户ID_1", "nunique"),
            被互动强度总和=("互动强度", "sum"),
        )
        .rename(columns={"用户ID_2": "用户ID"})
    )
    result = outgoing.merge(incoming, on="用户ID", how="outer")
    numeric = [column for column in result.columns if column != "用户ID"]
    result[numeric] = result[numeric].fillna(0).round().astype("int64")
    return result


def build_users(posts: pd.DataFrame, profiles: pd.DataFrame, relations: pd.DataFrame) -> pd.DataFrame:
    post_rows = posts.copy()
    post_rows["自动保留标记"] = post_rows["筛选状态"].str.startswith("自动保留").astype(int)
    post_rows["待复核标记"] = post_rows["筛选状态"].eq("待人工复核").astype(int)
    post_rows["主题数"] = post_rows["主题类别"].str.split("|").str.len()

    users = post_rows.groupby("用户ID", as_index=False).agg(
        数据昵称=("用户昵称", mode_non_empty),
        候选微博数=("微博ID", "nunique"),
        自动保留微博数=("自动保留标记", "sum"),
        待复核微博数=("待复核标记", "sum"),
        首次相关发文时间=("发布时间", "min"),
        最近相关发文时间=("发布时间", "max"),
        相关微博获赞总数=("点赞数", "sum"),
        相关微博评论总数=("评论数", "sum"),
        相关微博转发总数=("转发数", "sum"),
        来源关键词数=("源关键词", lambda values: len({item for value in values for item in value.split("|") if item})),
        来源关键词=("源关键词", lambda values: join_unique(values, 1500)),
    )

    category_count_columns: list[str] = []
    for category in [column.removeprefix("类别_") for column in post_rows.columns if column.startswith("类别_")]:
        counts = post_rows.groupby("用户ID")[f"类别_{category}"].sum().rename(f"{category}微博数")
        users = users.merge(counts, left_on="用户ID", right_index=True, how="left")
        category_count_columns.append(f"{category}微博数")

    users = users.merge(profiles, on="用户ID", how="left")
    users = users.merge(relations, on="用户ID", how="left")
    users["属性完整标记"] = users["属性表昵称"].notna().astype(int)
    users["存在关系标记"] = users["互动记录数"].fillna(0).gt(0).astype(int)
    users["涉及主题类别数"] = users[category_count_columns].gt(0).sum(axis=1)
    users["高可信重复参与标记"] = users["自动保留微博数"].ge(2).astype(int)

    core = users["自动保留微博数"].gt(0) & users["属性完整标记"].eq(1) & users["存在关系标记"].eq(1)
    expanded = (
        ~core
        & users["属性完整标记"].eq(1)
        & users["存在关系标记"].eq(1)
        & (users["待复核微博数"].ge(2) | users["来源关键词数"].ge(2))
    )
    users["样本层级"] = np.select(
        [core & users["高可信重复参与标记"].eq(1), core, expanded],
        ["核心样本-重复参与", "核心样本-单次参与", "扩展样本-待复核"],
        default="候选用户-暂不建模",
    )
    users["人工复核备注"] = ""

    numeric_columns = [
        "粉丝数", "关注数", "微博数", "属性记录数", "IP海南标记", "互动记录数", "互动对象数",
        "互动强度总和", "加权互动总和", "点赞记录数", "评论记录数", "转发记录数", "核心用户关系记录数",
        "核心互动对象数", "被核心用户互动记录数", "核心互动来源数", "被互动强度总和",
    ]
    for column in numeric_columns:
        if column not in users:
            users[column] = 0
        users[column] = users[column].fillna(0).round().astype("int64")
    text_columns = ["属性表昵称", "IP", "微博认证", "简介", "属性关键词", "认证状态", "账号类型"]
    for column in text_columns:
        if column not in users:
            users[column] = ""
        users[column] = users[column].fillna("")
    users.sort_values(
        ["样本层级", "自动保留微博数", "加权互动总和"],
        ascending=[True, False, False],
        inplace=True,
    )
    return users


def main() -> None:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    rules = json.loads(args.rules.read_text(encoding="utf-8"))

    posts, stats = build_posts(args.input_dir, rules)
    profiles = build_profiles(args.input_dir)
    candidate_users = set(posts["用户ID"])
    relations = build_relations(args.input_dir, candidate_users)
    users = build_users(posts, profiles, relations)

    related = posts[posts["筛选状态"].str.startswith("自动保留")].copy()
    pending = posts[posts["筛选状态"].eq("待人工复核")].copy()
    core_users = users[users["样本层级"].str.startswith("核心样本")].copy()

    stats.update(
        {
            "候选用户数": int(users["用户ID"].nunique()),
            "自动保留涉及用户数": int(users.loc[users["自动保留微博数"].gt(0), "用户ID"].nunique()),
            "核心样本用户数": int(len(core_users)),
            "核心样本重复参与用户数": int(core_users["样本层级"].eq("核心样本-重复参与").sum()),
            "核心样本单次参与用户数": int(core_users["样本层级"].eq("核心样本-单次参与").sum()),
            "扩展样本待复核用户数": int(users["样本层级"].eq("扩展样本-待复核").sum()),
        }
    )
    category_summary = {
        category: int(related[f"类别_{category}"].sum())
        for category in rules["categories"]
    }
    stats["主题类别微博数"] = category_summary

    post_columns = [
        "微博ID", "用户ID", "用户昵称", "微博正文", "发布时间", "发布位置", "点赞数", "评论数", "转发数",
        "源关键词", "关联词标签", "主题类别", "筛选状态", "筛选原因", "强关联证据", "负向证据", "地域证据", "民族证据",
        "文化证据", "筛选得分", "重复采集行数", "原始链接", "人工复核结论",
    ]
    related[post_columns].to_csv(args.output_dir / "related_weibo_posts.csv", index=False, encoding="utf-8-sig")
    pending[post_columns].to_csv(args.output_dir / "pending_review_posts.csv", index=False, encoding="utf-8-sig")
    users.to_csv(args.output_dir / "all_candidate_users.csv", index=False, encoding="utf-8-sig")
    core_users.to_csv(args.output_dir / "core_users.csv", index=False, encoding="utf-8-sig")
    related[post_columns].to_json(
        args.output_dir / "related_weibo_posts.json", orient="split", index=False, force_ascii=False, date_format="iso"
    )
    pending[post_columns].to_json(
        args.output_dir / "pending_review_posts.json", orient="split", index=False, force_ascii=False, date_format="iso"
    )
    core_users.to_json(
        args.output_dir / "core_users.json", orient="split", index=False, force_ascii=False, date_format="iso"
    )

    review_sample = pending.sample(min(500, len(pending)), random_state=20260829).copy()
    review_sample.sort_values(["源关键词", "筛选得分"], ascending=[True, False], inplace=True)
    review_sample[post_columns].to_csv(args.output_dir / "manual_review_sample.csv", index=False, encoding="utf-8-sig")
    review_sample[post_columns].to_json(
        args.output_dir / "manual_review_sample.json", orient="split", index=False, force_ascii=False, date_format="iso"
    )
    (args.output_dir / "summary.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
