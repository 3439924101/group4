from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict, deque
from pathlib import Path

import numpy as np
import pandas as pd


CATEGORY_COLUMNS = [
    "民族节庆微博数",
    "非遗技艺微博数",
    "民族饮食微博数",
    "民族文化景点微博数",
    "民族歌舞民俗微博数",
]

ACCOUNT_TYPES = {
    "媒体/政府/文化机构": "账号类型_媒体政府文化机构",
    "旅游内容创作者": "账号类型_旅游内容创作者",
    "美食生活创作者": "账号类型_美食生活创作者",
    "娱乐兴趣账号": "账号类型_娱乐兴趣账号",
    "其他认证账号": "账号类型_其他认证账号",
    "普通未认证用户": "账号类型_普通未认证用户",
}


def parse_args() -> argparse.Namespace:
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description="构建微博核心用户特征表与关系表")
    parser.add_argument(
        "--processed-dir",
        type=Path,
        default=root / "outputs" / "research_object_tables" / "processed_data",
    )
    parser.add_argument(
        "--relation-file",
        type=Path,
        default=root / "海自数据采集" / "微博采集结果" / "user_relations.csv",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=root / "outputs" / "modeling_tables",
    )
    return parser.parse_args()


def clean_id(series: pd.Series) -> pd.Series:
    return series.fillna("").astype(str).str.strip().str.replace(r"\.0$", "", regex=True)


def load_core_users(processed_dir: Path) -> pd.DataFrame:
    users = pd.read_csv(
        processed_dir / "core_users.csv",
        encoding="utf-8-sig",
        dtype={"用户ID": str},
        low_memory=False,
    )
    users["用户ID"] = clean_id(users["用户ID"])
    return users


def load_source_relations(relation_file: Path, core_ids: set[str]) -> pd.DataFrame:
    chunks: list[pd.DataFrame] = []
    for chunk in pd.read_csv(
        relation_file,
        encoding="utf-8-sig",
        dtype=str,
        usecols=["用户ID_1", "关系类型", "用户ID_2", "互动强度", "采集时间"],
        chunksize=400_000,
        low_memory=False,
    ):
        chunk["用户ID_1"] = clean_id(chunk["用户ID_1"])
        chunk["用户ID_2"] = clean_id(chunk["用户ID_2"])
        chunk = chunk[
            chunk["用户ID_1"].isin(core_ids)
            & chunk["用户ID_2"].ne("")
            & chunk["用户ID_1"].ne(chunk["用户ID_2"])
        ].copy()
        if not chunk.empty:
            chunks.append(chunk)
    if not chunks:
        return pd.DataFrame(columns=["用户ID_1", "关系类型", "用户ID_2", "互动强度", "采集时间"])
    relations = pd.concat(chunks, ignore_index=True)
    relations["互动强度"] = pd.to_numeric(relations["互动强度"], errors="coerce").fillna(1).clip(lower=1)
    relations["采集时间"] = pd.to_datetime(relations["采集时间"], errors="coerce")
    return relations


def aggregate_edges(relations: pd.DataFrame, users: pd.DataFrame) -> pd.DataFrame:
    pair_columns = ["用户ID_1", "用户ID_2"]
    if relations.empty:
        columns = [
            "源用户ID", "目标用户ID", "总记录数", "点赞记录数", "点赞强度", "评论记录数", "评论强度",
            "转发记录数", "转发强度", "原始互动强度", "加权互动强度", "互惠关系标记",
            "首次采集时间", "最近采集时间", "源用户昵称", "目标用户昵称", "源账号类型", "目标账号类型",
        ]
        return pd.DataFrame(columns=columns)

    edges = relations.groupby(pair_columns, as_index=False).agg(
        总记录数=("关系类型", "size"),
        原始互动强度=("互动强度", "sum"),
        首次采集时间=("采集时间", "min"),
        最近采集时间=("采集时间", "max"),
    )
    for relation_type, label in [("点赞", "点赞"), ("评论", "评论"), ("转发", "转发")]:
        selected = relations[relations["关系类型"].eq(relation_type)]
        typed = selected.groupby(pair_columns, as_index=False).agg(
            **{f"{label}记录数": ("关系类型", "size"), f"{label}强度": ("互动强度", "sum")}
        )
        edges = edges.merge(typed, on=pair_columns, how="left")

    count_columns = ["总记录数", "点赞记录数", "点赞强度", "评论记录数", "评论强度", "转发记录数", "转发强度", "原始互动强度"]
    edges[count_columns] = edges[count_columns].fillna(0).round().astype("int64")
    edges["加权互动强度"] = edges["点赞强度"] + 2 * edges["评论强度"] + 3 * edges["转发强度"]

    pairs = set(zip(edges["用户ID_1"], edges["用户ID_2"]))
    edges["互惠关系标记"] = [
        int((row.用户ID_2, row.用户ID_1) in pairs)
        for row in edges.itertuples(index=False)
    ]

    user_lookup = users.set_index("用户ID")
    nickname = user_lookup["数据昵称"].fillna("").to_dict()
    account_type = user_lookup["账号类型"].fillna("").to_dict()
    edges["源用户昵称"] = edges["用户ID_1"].map(nickname).fillna("")
    edges["目标用户昵称"] = edges["用户ID_2"].map(nickname).fillna("")
    edges["源账号类型"] = edges["用户ID_1"].map(account_type).fillna("")
    edges["目标账号类型"] = edges["用户ID_2"].map(account_type).fillna("")
    edges.rename(columns={"用户ID_1": "源用户ID", "用户ID_2": "目标用户ID"}, inplace=True)
    edges.sort_values(["加权互动强度", "总记录数"], ascending=False, inplace=True)
    return edges[
        [
            "源用户ID", "目标用户ID", "源用户昵称", "目标用户昵称", "源账号类型", "目标账号类型",
            "总记录数", "点赞记录数", "点赞强度", "评论记录数", "评论强度", "转发记录数", "转发强度",
            "原始互动强度", "加权互动强度", "互惠关系标记", "首次采集时间", "最近采集时间",
        ]
    ]


def pagerank(nodes: list[str], edges: pd.DataFrame, damping: float = 0.85) -> dict[str, float]:
    count = len(nodes)
    if count == 0:
        return {}
    outgoing: dict[str, list[tuple[str, float]]] = defaultdict(list)
    out_weight: dict[str, float] = defaultdict(float)
    for row in edges.itertuples(index=False):
        weight = max(float(row.加权互动强度), 1.0)
        outgoing[row.源用户ID].append((row.目标用户ID, weight))
        out_weight[row.源用户ID] += weight

    rank = {node: 1.0 / count for node in nodes}
    base = (1.0 - damping) / count
    for _ in range(200):
        new_rank = {node: base for node in nodes}
        dangling = sum(rank[node] for node in nodes if out_weight[node] == 0)
        dangling_share = damping * dangling / count
        for node in nodes:
            new_rank[node] += dangling_share
        for source, targets in outgoing.items():
            factor = damping * rank[source] / out_weight[source]
            for target, weight in targets:
                new_rank[target] += factor * weight
        delta = sum(abs(new_rank[node] - rank[node]) for node in nodes)
        rank = new_rank
        if delta < 1e-12:
            break
    return rank


def network_metrics(nodes: list[str], edges: pd.DataFrame) -> pd.DataFrame:
    directed_pairs = set(zip(edges["源用户ID"], edges["目标用户ID"]))
    out_neighbors: dict[str, set[str]] = {node: set() for node in nodes}
    in_neighbors: dict[str, set[str]] = {node: set() for node in nodes}
    undirected: dict[str, set[str]] = {node: set() for node in nodes}
    weighted_out = defaultdict(float)
    weighted_in = defaultdict(float)
    for row in edges.itertuples(index=False):
        source, target = row.源用户ID, row.目标用户ID
        weight = float(row.加权互动强度)
        out_neighbors[source].add(target)
        in_neighbors[target].add(source)
        undirected[source].add(target)
        undirected[target].add(source)
        weighted_out[source] += weight
        weighted_in[target] += weight

    parent = {node: node for node in nodes}
    size = {node: 1 for node in nodes}

    def find(node: str) -> str:
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    def union(left: str, right: str) -> None:
        root_left, root_right = find(left), find(right)
        if root_left == root_right:
            return
        if size[root_left] < size[root_right]:
            root_left, root_right = root_right, root_left
        parent[root_right] = root_left
        size[root_left] += size[root_right]

    for source, target in directed_pairs:
        union(source, target)
    component_members: dict[str, list[str]] = defaultdict(list)
    for node in nodes:
        component_members[find(node)].append(node)
    ordered_components = sorted(component_members.values(), key=lambda values: (-len(values), min(values)))
    component_id: dict[str, int] = {}
    component_size: dict[str, int] = {}
    for index, members in enumerate(ordered_components, start=1):
        for node in members:
            component_id[node] = index
            component_size[node] = len(members)

    page_rank = pagerank(nodes, edges)
    rows: list[dict] = []
    for node in nodes:
        neighbors = undirected[node]
        degree = len(neighbors)
        if degree < 2:
            clustering = 0.0
        else:
            linked_pairs = sum(len(undirected[neighbor] & neighbors) for neighbor in neighbors) / 2
            clustering = linked_pairs / (degree * (degree - 1) / 2)
        reciprocal_out = sum((target, node) in directed_pairs for target in out_neighbors[node])
        rows.append(
            {
                "用户ID": node,
                "核心图出度": len(out_neighbors[node]),
                "核心图入度": len(in_neighbors[node]),
                "核心图总邻居数": degree,
                "核心图加权出度": weighted_out[node],
                "核心图加权入度": weighted_in[node],
                "核心图PageRank": page_rank.get(node, 0.0),
                "核心图局部聚类系数": clustering,
                "核心图互惠出边数": reciprocal_out,
                "核心图互惠率": reciprocal_out / len(out_neighbors[node]) if out_neighbors[node] else 0.0,
                "核心图连通分量编号": component_id[node],
                "核心图连通分量规模": component_size[node],
                "核心图孤立标记": int(degree == 0),
            }
        )
    return pd.DataFrame(rows)


def safe_ratio(numerator: pd.Series, denominator: pd.Series) -> pd.Series:
    return numerator.astype(float) / denominator.astype(float).replace(0, np.nan)


def build_features(users: pd.DataFrame, metrics: pd.DataFrame) -> pd.DataFrame:
    features = users.merge(metrics, on="用户ID", how="left")
    numeric_fill = [column for column in metrics.columns if column != "用户ID"]
    features[numeric_fill] = features[numeric_fill].fillna(0)

    for column in ["粉丝数", "关注数", "微博数", "相关微博获赞总数", "相关微博评论总数", "相关微博转发总数"]:
        features[f"log1p_{column}"] = np.log1p(pd.to_numeric(features[column], errors="coerce").fillna(0).clip(lower=0))
    features["粉丝关注比"] = safe_ratio(features["粉丝数"], features["关注数"] + 1).fillna(0)
    features["log1p_粉丝关注比"] = np.log1p(features["粉丝关注比"].clip(lower=0))
    features["认证标记"] = features["认证状态"].eq("已认证").astype(int)
    features["地域类型"] = np.select(
        [
            features["IP"].fillna("").str.startswith("海南"),
            features["IP"].fillna("").str.contains("海外"),
            features["IP"].fillna("").isin(["", "其他"]),
        ],
        ["海南", "海外", "未知/其他"],
        default="其他国内",
    )
    for category in ["海南", "其他国内", "海外", "未知/其他"]:
        features[f"地域类型_{category.replace('/', '')}"] = features["地域类型"].eq(category).astype(int)
    for category, column in ACCOUNT_TYPES.items():
        features[column] = features["账号类型"].eq(category).astype(int)

    post_denominator = features["自动保留微博数"].replace(0, np.nan)
    for column in CATEGORY_COLUMNS:
        features[column.replace("微博数", "占比")] = (features[column] / post_denominator).fillna(0)
    features["平均每条获赞"] = safe_ratio(features["相关微博获赞总数"], features["自动保留微博数"]).fillna(0)
    features["平均每条评论"] = safe_ratio(features["相关微博评论总数"], features["自动保留微博数"]).fillna(0)
    features["平均每条转发"] = safe_ratio(features["相关微博转发总数"], features["自动保留微博数"]).fillna(0)
    for column in ["平均每条获赞", "平均每条评论", "平均每条转发"]:
        features[f"log1p_{column}"] = np.log1p(features[column].clip(lower=0))

    first_date = pd.to_datetime(features["首次相关发文时间"], errors="coerce")
    last_date = pd.to_datetime(features["最近相关发文时间"], errors="coerce")
    features["相关活跃跨度天数"] = (last_date - first_date).dt.days.fillna(0).clip(lower=0).astype(int)
    features["最近相关发文年份"] = last_date.dt.year.fillna(0).astype(int)

    interaction_denominator = features["互动记录数"].replace(0, np.nan)
    for column in ["点赞记录数", "评论记录数", "转发记录数"]:
        features[column.replace("记录数", "记录占比")] = (features[column] / interaction_denominator).fillna(0)
    features["外围互动对象数"] = (features["互动对象数"] - features["核心互动对象数"]).clip(lower=0)
    features["核心互动对象占比"] = safe_ratio(features["核心互动对象数"], features["互动对象数"]).fillna(0)
    features["核心关系记录占比"] = safe_ratio(features["核心用户关系记录数"], features["互动记录数"]).fillna(0)
    for column in [
        "互动记录数", "互动对象数", "互动强度总和", "加权互动总和", "核心互动对象数", "被核心用户互动记录数",
        "核心互动来源数", "被互动强度总和", "外围互动对象数", "核心图出度", "核心图入度", "核心图总邻居数",
        "核心图加权出度", "核心图加权入度",
    ]:
        features[f"log1p_{column}"] = np.log1p(pd.to_numeric(features[column], errors="coerce").fillna(0).clip(lower=0))

    features["特征版本"] = "v1.0"
    features["建议用于聚类"] = 1

    identity = ["用户ID", "数据昵称", "样本层级", "账号类型", "认证状态", "地域类型", "IP", "微博认证", "特征版本", "建议用于聚类"]
    ordered = identity + [column for column in features.columns if column not in identity and column not in ["简介", "属性关键词", "来源关键词", "人工复核备注"]]
    return features[ordered]


def build_validation_sample(processed_dir: Path) -> pd.DataFrame:
    dtype = {"微博ID": str, "用户ID": str}
    related = pd.read_csv(processed_dir / "related_weibo_posts.csv", encoding="utf-8-sig", dtype=dtype, low_memory=False)
    pending = pd.read_csv(processed_dir / "pending_review_posts.csv", encoding="utf-8-sig", dtype=dtype, low_memory=False)

    strong = related[related["筛选状态"].eq("自动保留-强关联")]
    combined = related[related["筛选状态"].eq("自动保留-组合条件")]
    strong_sample = strong.sample(min(150, len(strong)), random_state=20260829)
    combined_sample = combined.sample(min(50, len(combined)), random_state=20260830)
    auto_sample = pd.concat([strong_sample, combined_sample], ignore_index=True)
    if len(auto_sample) < 200:
        remaining = related.drop(auto_sample.index, errors="ignore")
        auto_sample = pd.concat(
            [auto_sample, remaining.sample(min(200 - len(auto_sample), len(remaining)), random_state=20260831)],
            ignore_index=True,
        )
    pending_sample = pending.sample(min(200, len(pending)), random_state=20260832)
    auto_sample["样本来源"] = "自动保留"
    pending_sample["样本来源"] = "待复核"
    sample = pd.concat([auto_sample, pending_sample], ignore_index=True)
    sample.insert(0, "样本编号", [f"V{index:03d}" for index in range(1, len(sample) + 1)])
    for column in ["标注人1", "标注人1结论", "标注人2", "标注人2结论", "最终结论", "错误类型", "备注"]:
        sample[column] = ""
    columns = [
        "样本编号", "样本来源", "微博ID", "用户ID", "用户昵称", "微博正文", "发布时间", "源关键词", "主题类别",
        "筛选状态", "筛选原因", "强关联证据", "地域证据", "民族证据", "文化证据", "原始链接",
        "标注人1", "标注人1结论", "标注人2", "标注人2结论", "最终结论", "错误类型", "备注",
    ]
    return sample[columns]


def feature_definitions(features: pd.DataFrame) -> pd.DataFrame:
    definitions: list[dict[str, str]] = []
    for column in features.columns:
        if column in ["用户ID", "数据昵称", "样本层级", "特征版本"]:
            view, use = "标识", "否"
        elif column.startswith("账号类型_") or column.startswith("地域类型_") or column in ["粉丝数", "关注数", "微博数", "认证标记", "IP海南标记", "粉丝关注比"] or column.startswith("log1p_粉丝") or column == "log1p_关注数" or column == "log1p_微博数":
            view, use = "用户属性", "是"
        elif any(key in column for key in ["民族节庆", "非遗技艺", "民族饮食", "民族文化景点", "民族歌舞民俗", "相关微博", "平均每条", "相关活跃", "来源关键词数", "涉及主题类别数"]):
            view, use = "内容兴趣", "是"
        elif column.startswith("核心图"):
            view, use = "核心网络", "是"
        elif any(key in column for key in ["互动", "点赞记录", "评论记录", "转发记录", "加权互动"]):
            view, use = "互动行为", "是"
        else:
            view, use = "辅助字段", "视情况"
        if column.startswith("log1p_"):
            formula = "log(1+x)，降低头部大账号和极端互动值影响"
        elif column.endswith("占比"):
            formula = "对应数量 / 分母数量"
        elif column == "核心图PageRank":
            formula = "基于核心用户有向加权图，阻尼系数0.85"
        elif column == "核心图局部聚类系数":
            formula = "无向邻居之间实际连接数 / 可能连接数"
        elif column == "加权互动总和":
            formula = "点赞×1 + 评论×2 + 转发×3"
        else:
            formula = "原始汇总值或类别编码"
        definitions.append({"字段名": column, "特征视图": view, "建议建模": use, "计算或含义": formula})
    return pd.DataFrame(definitions)


def write_outputs(
    output_dir: Path,
    features: pd.DataFrame,
    edges: pd.DataFrame,
    core_edges: pd.DataFrame,
    validation: pd.DataFrame,
    definitions: pd.DataFrame,
    summary: dict,
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    tables = {
        "user_features": features,
        "user_edges": edges,
        "core_user_edges": core_edges,
        "screening_validation_sample": validation,
        "feature_definitions": definitions,
    }
    for name, table in tables.items():
        table.to_csv(output_dir / f"{name}.csv", index=False, encoding="utf-8-sig")
        table.to_json(output_dir / f"{name}.json", orient="split", index=False, force_ascii=False, date_format="iso")
    (output_dir / "modeling_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> None:
    args = parse_args()
    users = load_core_users(args.processed_dir)
    nodes = users["用户ID"].tolist()
    core_id_set = set(nodes)
    relations = load_source_relations(args.relation_file, core_id_set)
    edges = aggregate_edges(relations, users)
    edges.insert(2, "目标是否核心用户", edges["目标用户ID"].isin(core_id_set).astype(int))
    core_edges = edges[edges["目标是否核心用户"].eq(1)].copy()
    metrics = network_metrics(nodes, core_edges)
    features = build_features(users, metrics)
    validation = build_validation_sample(args.processed_dir)
    definitions = feature_definitions(features)

    component_sizes = metrics.groupby("核心图连通分量编号").size().sort_values(ascending=False)
    summary = {
        "核心用户数": int(len(features)),
        "核心用户对外关系原始记录数": int(len(relations)),
        "核心用户对外有向边数": int(len(edges)),
        "核心用户内部关系原始记录数": int(relations["用户ID_2"].isin(core_id_set).sum()),
        "核心用户内部有向边数": int(len(core_edges)),
        "核心图非孤立用户数": int((metrics["核心图孤立标记"] == 0).sum()),
        "核心图孤立用户数": int(metrics["核心图孤立标记"].sum()),
        "核心图连通分量数": int(metrics["核心图连通分量编号"].nunique()),
        "最大连通分量规模": int(component_sizes.iloc[0]) if not component_sizes.empty else 0,
        "核心内部互惠有向边数": int(core_edges["互惠关系标记"].sum()) if not core_edges.empty else 0,
        "对外点赞强度总和": int(edges["点赞强度"].sum()) if not edges.empty else 0,
        "对外评论强度总和": int(edges["评论强度"].sum()) if not edges.empty else 0,
        "对外转发强度总和": int(edges["转发强度"].sum()) if not edges.empty else 0,
        "验证样本数": int(len(validation)),
        "自动保留验证样本数": int(validation["样本来源"].eq("自动保留").sum()),
        "待复核验证样本数": int(validation["样本来源"].eq("待复核").sum()),
        "PageRank总和": float(metrics["核心图PageRank"].sum()),
    }
    write_outputs(args.output_dir, features, edges, core_edges, validation, definitions, summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
