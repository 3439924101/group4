from __future__ import annotations

import json
import math
import re
from collections import Counter
from itertools import combinations
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "visual-system" / "src" / "data" / "dashboard.json"

POSTS_PATH = ROOT / "outputs" / "research_object_tables_v2" / "processed_data" / "related_weibo_posts.csv"
PENDING_POSTS_PATH = ROOT / "outputs" / "research_object_tables_v2" / "processed_data" / "pending_review_posts.csv"
SCREENING_SUMMARY_PATH = ROOT / "outputs" / "research_object_tables_v2" / "processed_data" / "summary.json"
FEATURES_PATH = ROOT / "outputs" / "modeling_tables_v2" / "user_features.csv"
EDGES_PATH = ROOT / "outputs" / "modeling_tables_v2" / "core_user_edges.csv"
MODELING_SUMMARY_PATH = ROOT / "outputs" / "modeling_tables_v2" / "modeling_summary.json"
K2_ASSIGNMENTS_PATH = ROOT / "outputs" / "baseline_clustering" / "cluster_assignments.csv"
K2_SUMMARY_PATH = ROOT / "outputs" / "baseline_clustering" / "cluster_summary.csv"
K3_ASSIGNMENTS_PATH = ROOT / "outputs" / "interpretive_clustering_k3" / "cluster_assignments.csv"
K3_SUMMARY_PATH = ROOT / "outputs" / "interpretive_clustering_k3" / "cluster_summary.csv"
K_METRICS_PATH = ROOT / "outputs" / "interpretive_clustering_k3" / "kmeans_metrics.csv"
MODEL_COMPARISON_PATH = ROOT / "outputs" / "model_comparison" / "model_comparison.csv"
K3_REPRESENTATIVES_PATH = ROOT / "outputs" / "interpretive_clustering_k3" / "representative_users.csv"

TOPIC_NAMES = ["民族节庆", "非遗技艺", "民族饮食", "民族文化景点", "民族歌舞民俗"]


K2_NAMES = {
    1: "低频个体参与者",
    2: "机构与高影响传播者",
}

K3_NAMES = {
    1: "低频个体参与者",
    2: "高影响力机构传播者",
    3: "核心互动型传播者",
}


def read_csv(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, encoding="utf-8-sig", dtype={"用户ID": str}, low_memory=False).fillna("")


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def number(value: Any, digits: int = 4) -> int | float | None:
    if value == "" or value is None:
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(result):
        return None
    if result.is_integer():
        return int(result)
    return round(result, digits)


def text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def truncate(value: Any, length: int = 220) -> str:
    value = text(value).replace("\r", " ").replace("\n", " ")
    return value if len(value) <= length else f"{value[:length]}..."


def count_values(series: pd.Series, limit: int | None = None) -> list[dict[str, Any]]:
    counts = series.astype(str).replace("", "未知").value_counts()
    if limit:
        counts = counts.head(limit)
    return [{"name": str(name), "value": int(value)} for name, value in counts.items()]


def cluster_profiles(frame: pd.DataFrame, names: dict[int, str]) -> list[dict[str, Any]]:
    rows = []
    for record in frame.to_dict("records"):
        cluster = int(record["聚类编号"])
        rows.append(
            {
                "cluster": cluster,
                "name": names[cluster],
                "users": int(record["用户数"]),
                "share": number(record["用户占比"]),
                "accountType": text(record["主要账号类型"]),
                "region": text(record["主要地域类型"]),
                "topic": text(record["主导内容主题"]),
                "medianFollowers": number(record["粉丝数中位数"]),
                "meanPosts": number(record["相关微博数均值"]),
                "meanTopics": number(record["主题类别数均值"]),
                "medianLikes": number(record["平均每条获赞中位数"]),
                "medianInteractions": number(record["互动记录数中位数"]),
                "medianObjects": number(record["互动对象数中位数"]),
                "medianWeighted": number(record["加权互动总和中位数"]),
                "connectedShare": number(record["核心网络非孤立占比"]),
            }
        )
    return rows


def composition(assignments: pd.DataFrame, column: str) -> list[dict[str, Any]]:
    grouped = assignments.groupby(["聚类编号", column]).size().reset_index(name="value")
    return [
        {"cluster": int(row["聚类编号"]), "name": text(row[column]) or "未知", "value": int(row["value"])}
        for _, row in grouped.iterrows()
    ]


def assignment_points(frame: pd.DataFrame, names: dict[int, str]) -> list[dict[str, Any]]:
    return [
        {
            "id": text(row["用户ID"]),
            "name": text(row["数据昵称"]) or "未命名用户",
            "accountType": text(row["账号类型"]) or "未知",
            "region": text(row["地域类型"]) or "未知",
            "cluster": int(row["聚类编号"]),
            "clusterName": names[int(row["聚类编号"])],
            "x": number(row["PCA1"]),
            "y": number(row["PCA2"]),
            "distance": number(row["到聚类中心距离"]),
        }
        for _, row in frame.iterrows()
    ]


def box_stats(values: pd.Series) -> list[int | float | None]:
    numeric = pd.to_numeric(values, errors="coerce").dropna()
    if numeric.empty:
        return [None, None, None, None, None]
    q1, median, q3 = numeric.quantile([0.25, 0.5, 0.75]).tolist()
    iqr = q3 - q1
    lower = numeric[numeric >= q1 - 1.5 * iqr].min()
    upper = numeric[numeric <= q3 + 1.5 * iqr].max()
    return [number(lower), number(q1), number(median), number(q3), number(upper)]


def post_record(row: pd.Series, length: int = 260) -> dict[str, Any]:
    topics = text(row["主题类别"]).split("|") if text(row["主题类别"]) else []
    return {
        "id": text(row["微博ID"]),
        "userId": text(row["用户ID"]),
        "userName": text(row["用户昵称"]) or "未命名用户",
        "text": truncate(row["微博正文"], length),
        "date": text(row["发布时间"]),
        "location": text(row["发布位置"]),
        "likes": number(row["点赞数"]),
        "comments": number(row["评论数"]),
        "reposts": number(row["转发数"]),
        "engagement": number(row["互动量"]),
        "keyword": text(row["源关键词"]),
        "topics": topics,
        "url": text(row["原始链接"]),
    }


def audit_record(row: pd.Series, group: str) -> dict[str, Any]:
    record = post_record(row, 360)
    record.update(
        {
            "group": group,
            "status": text(row["筛选状态"]),
            "reason": text(row["筛选原因"]),
            "score": number(row["筛选得分"]),
            "strongEvidence": text(row["强关联证据"]),
            "negativeEvidence": text(row["负向证据"]),
            "geoEvidence": text(row["地域证据"]),
            "ethnicEvidence": text(row["民族证据"]),
            "cultureEvidence": text(row["文化证据"]),
            "duplicateRows": number(row["重复采集行数"]),
        }
    )
    return record


def stratified_audit_samples(frame: pd.DataFrame, group: str, limit: int = 100) -> list[dict[str, Any]]:
    ordered = frame.sort_values(["互动量", "筛选得分", "发布时间"], ascending=False)
    chunks = [part.head(18) for _, part in ordered.groupby("筛选原因", sort=False)]
    combined = pd.concat(chunks, ignore_index=False) if chunks else ordered.head(0)
    combined = pd.concat([combined, ordered.head(limit)], ignore_index=False)
    combined = combined[~combined.index.duplicated(keep="first")].head(limit)
    return [audit_record(row, group) for _, row in combined.iterrows()]


def main() -> None:
    posts = read_csv(POSTS_PATH)
    pending_posts = read_csv(PENDING_POSTS_PATH)
    features = read_csv(FEATURES_PATH)
    k2 = read_csv(K2_ASSIGNMENTS_PATH)
    k3 = read_csv(K3_ASSIGNMENTS_PATH)
    edges = pd.read_csv(EDGES_PATH, encoding="utf-8-sig", dtype={"源用户ID": str, "目标用户ID": str}, low_memory=False).fillna("")
    screening_summary = read_json(SCREENING_SUMMARY_PATH)
    modeling_summary = read_json(MODELING_SUMMARY_PATH)

    post_dates = pd.to_datetime(posts["发布时间"], errors="coerce")
    valid_dates = post_dates.dropna()
    yearly = valid_dates.dt.year.value_counts().sort_index()
    monthly = valid_dates.dt.to_period("M").value_counts().sort_index()

    topics = Counter()
    for value in posts["主题类别"].astype(str):
        for topic in value.split("|"):
            if topic.strip():
                topics[topic.strip()] += 1

    posts_numeric = posts.copy()
    for col in ["点赞数", "评论数", "转发数"]:
        posts_numeric[col] = pd.to_numeric(posts_numeric[col], errors="coerce").fillna(0)
    posts_numeric["互动量"] = posts_numeric[["点赞数", "评论数", "转发数"]].sum(axis=1)
    pending_numeric = pending_posts.copy()
    for col in ["点赞数", "评论数", "转发数", "筛选得分"]:
        pending_numeric[col] = pd.to_numeric(pending_numeric[col], errors="coerce").fillna(0)
    pending_numeric["互动量"] = pending_numeric[["点赞数", "评论数", "转发数"]].sum(axis=1)
    top_posts = posts_numeric.sort_values(["互动量", "发布时间"], ascending=False).head(30)

    posts_numeric["年份"] = pd.to_datetime(posts_numeric["发布时间"], errors="coerce").dt.year
    topic_year_counts = Counter()
    keyword_topic_counts = Counter()
    topic_pair_counts = Counter()
    hashtag_counts = Counter()
    top_keyword_names = [item[0] for item in posts_numeric["源关键词"].astype(str).value_counts().head(12).items()]
    for _, row in posts_numeric.iterrows():
        row_topics = [item.strip() for item in text(row["主题类别"]).split("|") if item.strip()]
        year = number(row["年份"])
        if year:
            for topic in row_topics:
                topic_year_counts[(str(year), topic)] += 1
        keyword = text(row["源关键词"])
        if keyword in top_keyword_names:
            for topic in row_topics:
                keyword_topic_counts[(keyword, topic)] += 1
        for left, right in combinations(sorted(set(row_topics)), 2):
            topic_pair_counts[(left, right)] += 1
        for tag in re.findall(r"#([^#\r\n]{2,40})#", text(row["微博正文"])):
            cleaned = re.sub(r"\s+", " ", tag).strip(" #")
            if cleaned:
                hashtag_counts[cleaned] += 1

    topic_year_rows = [
        {"year": year, "topic": topic, "value": int(value)}
        for (year, topic), value in sorted(topic_year_counts.items())
    ]
    keyword_topic_rows = [
        {"keyword": keyword, "topic": topic, "value": int(keyword_topic_counts[(keyword, topic)])}
        for keyword in top_keyword_names
        for topic in TOPIC_NAMES
    ]
    topic_cooccurrence = [
        {"source": left, "target": right, "value": int(value)}
        for (left, right), value in topic_pair_counts.most_common()
    ]
    top_posts_by_metric = {
        metric: [post_record(row) for _, row in posts_numeric.sort_values([column, "发布时间"], ascending=False).head(20).iterrows()]
        for metric, column in {"likes": "点赞数", "comments": "评论数", "reposts": "转发数"}.items()
    }

    feature_numeric_columns = [
        "粉丝数",
        "关注数",
        "微博数",
        "自动保留微博数",
        "涉及主题类别数",
        "互动记录数",
        "互动对象数",
        "加权互动总和",
        "点赞记录数",
        "评论记录数",
        "转发记录数",
        "相关微博获赞总数",
        "相关微博评论总数",
        "相关微博转发总数",
        "核心图出度",
        "核心图入度",
        "核心图PageRank",
        "核心图总邻居数",
        "核心图加权出度",
        "核心图加权入度",
        "核心图连通分量编号",
        "核心图连通分量规模",
        "核心图孤立标记",
        *[f"{topic}微博数" for topic in TOPIC_NAMES],
    ]
    for col in feature_numeric_columns:
        features[col] = pd.to_numeric(features[col], errors="coerce").fillna(0)

    k2_lookup = k2.set_index("用户ID")
    k3_lookup = k3.set_index("用户ID")
    feature_lookup = features.set_index("用户ID")

    users = []
    for _, row in features.iterrows():
        uid = text(row["用户ID"])
        row2 = k2_lookup.loc[uid]
        row3 = k3_lookup.loc[uid]
        cluster2 = int(row2["聚类编号"])
        cluster3 = int(row3["聚类编号"])
        users.append(
            {
                "id": uid,
                "name": text(row["数据昵称"]) or "未命名用户",
                "sampleTier": text(row["样本层级"]),
                "accountType": text(row["账号类型"]) or "未知",
                "verified": text(row["认证状态"]) or "未知",
                "region": text(row["地域类型"]) or "未知",
                "ip": text(row["IP"]) or "未知",
                "followers": number(row["粉丝数"]),
                "following": number(row["关注数"]),
                "weiboCount": number(row["微博数"]),
                "relatedPosts": number(row["自动保留微博数"]),
                "topicCount": number(row["涉及主题类别数"]),
                "firstPostDate": text(row["首次相关发文时间"]),
                "lastPostDate": text(row["最近相关发文时间"]),
                "topics": {topic: number(row[f"{topic}微博数"]) for topic in TOPIC_NAMES},
                "relatedEngagement": {
                    "likes": number(row["相关微博获赞总数"]),
                    "comments": number(row["相关微博评论总数"]),
                    "reposts": number(row["相关微博转发总数"]),
                },
                "interactionRecords": number(row["互动记录数"]),
                "interactionObjects": number(row["互动对象数"]),
                "weightedInteractions": number(row["加权互动总和"]),
                "interactionTypes": {
                    "likes": number(row["点赞记录数"]),
                    "comments": number(row["评论记录数"]),
                    "reposts": number(row["转发记录数"]),
                },
                "pageRank": number(row["核心图PageRank"], 8),
                "degree": number(row["核心图总邻居数"]),
                "inDegree": number(row["核心图入度"]),
                "outDegree": number(row["核心图出度"]),
                "weightedIn": number(row["核心图加权入度"]),
                "weightedOut": number(row["核心图加权出度"]),
                "component": number(row["核心图连通分量编号"]),
                "componentSize": number(row["核心图连通分量规模"]),
                "isolated": bool(int(row["核心图孤立标记"])),
                "cluster2": cluster2,
                "cluster2Name": K2_NAMES[cluster2],
                "cluster3": cluster3,
                "cluster3Name": K3_NAMES[cluster3],
            }
        )

    users_by_id = {item["id"]: item for item in users}
    core_user_ids = set(users_by_id)

    all_post_records = []
    for _, row in posts_numeric.iterrows():
        record = post_record(row, 360)
        user = users_by_id.get(record["userId"])
        parsed_date = pd.to_datetime(row["发布时间"], errors="coerce")
        record.update(
            {
                "year": int(parsed_date.year) if not pd.isna(parsed_date) else None,
                "cluster": user["cluster3"] if user else 0,
                "clusterName": user["cluster3Name"] if user else "未进入核心样本",
                "accountType": user["accountType"] if user else "非核心候选用户",
                "region": user["region"] if user else "未知/其他",
                "province": user["ip"].split()[0] if user and user["ip"] else "未知",
            }
        )
        all_post_records.append(record)

    keyword_counter = Counter()
    for record in all_post_records:
        tokens = {token.strip() for token in re.split(r"[|,，]", record["keyword"]) if token.strip()}
        keyword_counter.update(tokens)
    sankey_keywords = [name for name, _ in keyword_counter.most_common(10)]
    keyword_topic_links = Counter()
    topic_cluster_links = Counter()
    for record in all_post_records:
        tokens = {token.strip() for token in re.split(r"[|,，]", record["keyword"]) if token.strip()}
        for keyword in tokens & set(sankey_keywords):
            for topic in record["topics"]:
                keyword_topic_links[(keyword, topic)] += 1
        for topic in record["topics"]:
            topic_cluster_links[(topic, record["clusterName"])] += 1
    sankey_groups = [*K3_NAMES.values(), "未进入核心样本"]
    sankey_nodes = [
        *[{"name": f"关键词::{name}", "label": name, "level": 0} for name in sankey_keywords],
        *[{"name": f"主题::{name}", "label": name, "level": 1} for name in TOPIC_NAMES],
        *[{"name": f"群体::{name}", "label": name, "level": 2} for name in sankey_groups],
    ]
    sankey_links = [
        *[
            {"source": f"关键词::{source}", "target": f"主题::{target}", "value": int(value)}
            for (source, target), value in keyword_topic_links.items()
        ],
        *[
            {"source": f"主题::{source}", "target": f"群体::{target}", "value": int(value)}
            for (source, target), value in topic_cluster_links.items()
        ],
    ]

    audit_samples = [
        *stratified_audit_samples(posts_numeric, "高可信保留", 100),
        *stratified_audit_samples(pending_numeric, "待人工复核", 100),
    ]
    all_screening_statuses = pd.concat([posts["筛选状态"], pending_posts["筛选状态"]], ignore_index=True)
    all_screening_reasons = pd.concat([posts["筛选原因"], pending_posts["筛选原因"]], ignore_index=True)

    core_posts = posts_numeric[posts_numeric["用户ID"].astype(str).isin(core_user_ids)].copy()
    core_posts = core_posts.sort_values(["用户ID", "发布时间"], ascending=[True, False])
    user_posts = {
        str(uid): [post_record(row, 320) for _, row in group.head(30).iterrows()]
        for uid, group in core_posts.groupby("用户ID")
    }

    features_with_cluster = features.copy()
    features_with_cluster["聚类编号"] = features_with_cluster["用户ID"].map(k3_lookup["聚类编号"]).astype(int)
    benchmark_fields = {
        "followers": "粉丝数",
        "relatedPosts": "自动保留微博数",
        "interactionRecords": "互动记录数",
        "interactionObjects": "互动对象数",
        "weightedInteractions": "加权互动总和",
        "degree": "核心图总邻居数",
    }
    cluster_benchmarks = []
    for cluster in sorted(K3_NAMES):
        group = features_with_cluster[features_with_cluster["聚类编号"] == cluster]
        cluster_benchmarks.append(
            {
                "cluster": cluster,
                "name": K3_NAMES[cluster],
                "values": {key: number(group[column].mean()) for key, column in benchmark_fields.items()},
                "medians": {key: number(group[column].median()) for key, column in benchmark_fields.items()},
            }
        )

    cluster_topic_rows = []
    for cluster in sorted(K3_NAMES):
        group = features_with_cluster[features_with_cluster["聚类编号"] == cluster]
        for topic in TOPIC_NAMES:
            cluster_topic_rows.append(
                {
                    "cluster": cluster,
                    "name": K3_NAMES[cluster],
                    "topic": topic,
                    "value": int(group[f"{topic}微博数"].sum()),
                    "mean": number(group[f"{topic}微博数"].mean()),
                }
            )

    boxplot_fields = {
        "粉丝数": "粉丝数",
        "相关微博数": "自动保留微博数",
        "互动记录数": "互动记录数",
        "加权互动总和": "加权互动总和",
        "核心网络邻居数": "核心图总邻居数",
    }
    cluster_boxplots = {
        label: [
            {
                "cluster": cluster,
                "name": K3_NAMES[cluster],
                "values": box_stats(features_with_cluster.loc[features_with_cluster["聚类编号"] == cluster, column]),
            }
            for cluster in sorted(K3_NAMES)
        ]
        for label, column in boxplot_fields.items()
    }

    representative_frame = read_csv(K3_REPRESENTATIVES_PATH)
    representative_users = []
    for _, row in representative_frame[representative_frame["群体内代表顺序"].astype(int) <= 8].iterrows():
        uid = text(row["用户ID"])
        if uid not in users_by_id:
            continue
        representative_users.append({**users_by_id[uid], "rank": int(row["群体内代表顺序"]), "distance": number(row["到聚类中心距离"])})

    core_posts["聚类编号"] = core_posts["用户ID"].map(k3_lookup["聚类编号"])
    cluster_posts = {
        str(cluster): [
            post_record(row)
            for _, row in core_posts[core_posts["聚类编号"] == cluster]
            .sort_values(["互动量", "发布时间"], ascending=False)
            .head(12)
            .iterrows()
        ]
        for cluster in sorted(K3_NAMES)
    }

    network_ids = set(edges["源用户ID"].astype(str)) | set(edges["目标用户ID"].astype(str))
    network_nodes = []
    for uid in sorted(network_ids):
        row = feature_lookup.loc[uid]
        cluster3 = int(k3_lookup.loc[uid, "聚类编号"])
        network_nodes.append(
            {
                "id": uid,
                "name": text(row["数据昵称"]) or uid,
                "accountType": text(row["账号类型"]) or "未知",
                "cluster": cluster3,
                "clusterName": K3_NAMES[cluster3],
                "followers": number(row["粉丝数"]),
                "degree": number(row["核心图总邻居数"]),
                "inDegree": number(row["核心图入度"]),
                "outDegree": number(row["核心图出度"]),
                "weightedIn": number(row["核心图加权入度"]),
                "weightedOut": number(row["核心图加权出度"]),
                "pageRank": number(row["核心图PageRank"], 8),
                "component": number(row["核心图连通分量编号"]),
                "componentSize": number(row["核心图连通分量规模"]),
            }
        )

    network_edges = [
        {
            "source": text(row["源用户ID"]),
            "target": text(row["目标用户ID"]),
            "records": number(row["总记录数"]),
            "likes": number(row["点赞记录数"]),
            "comments": number(row["评论记录数"]),
            "reposts": number(row["转发记录数"]),
            "weight": number(row["加权互动强度"]),
            "reciprocal": bool(int(row["互惠关系标记"])),
        }
        for _, row in edges.iterrows()
    ]

    cluster_flow_counts = Counter()
    for edge in network_edges:
        source_cluster = int(k3_lookup.loc[edge["source"], "聚类编号"])
        target_cluster = int(k3_lookup.loc[edge["target"], "聚类编号"])
        key = (source_cluster, target_cluster)
        cluster_flow_counts[(key, "edges")] += 1
        cluster_flow_counts[(key, "weight")] += edge["weight"] or 0
        cluster_flow_counts[(key, "likes")] += edge["likes"] or 0
        cluster_flow_counts[(key, "comments")] += edge["comments"] or 0
        cluster_flow_counts[(key, "reposts")] += edge["reposts"] or 0
    cluster_flows = [
        {
            "source": source,
            "target": target,
            "sourceName": K3_NAMES[source],
            "targetName": K3_NAMES[target],
            "edges": int(cluster_flow_counts[((source, target), "edges")]),
            "weight": number(cluster_flow_counts[((source, target), "weight")]),
            "likes": int(cluster_flow_counts[((source, target), "likes")]),
            "comments": int(cluster_flow_counts[((source, target), "comments")]),
            "reposts": int(cluster_flow_counts[((source, target), "reposts")]),
        }
        for source in sorted(K3_NAMES)
        for target in sorted(K3_NAMES)
    ]
    network_rankings = {
        metric: sorted(network_nodes, key=lambda item: item.get(field) or 0, reverse=True)[:20]
        for metric, field in {
            "pageRank": "pageRank",
            "degree": "degree",
            "inDegree": "inDegree",
            "outDegree": "outDegree",
            "followers": "followers",
        }.items()
    }

    k_metrics = read_csv(K_METRICS_PATH)
    k_metrics = k_metrics[k_metrics["方案"] == "三视图等权"]
    k_metric_rows = [
        {
            "k": int(row["K"]),
            "silhouette": number(row["轮廓系数"]),
            "ch": number(row["CH指数"]),
            "dbi": number(row["DBI指数"]),
            "seedStability": number(row["稳定性ARI"]),
            "minimumCluster": number(row["最小簇规模"]),
            "minimumShare": number(row["最小簇占比"]),
        }
        for _, row in k_metrics.iterrows()
    ]

    model_comparison = read_csv(MODEL_COMPARISON_PATH)
    kmeans_comparison = model_comparison[model_comparison["模型"] == "KMeans"].sort_values(["K", "综合排名"])
    model_rows = [
        {
            "k": int(row["K"]),
            "silhouette": number(row["轮廓系数"]),
            "ch": number(row["CH指数"]),
            "dbi": number(row["DBI指数"]),
            "subsampleStability": number(row["子采样稳定性ARI均值"]),
            "minimumShare": number(row["最小簇占比"]),
            "score": number(row["综合得分"]),
            "rank": int(row["综合排名"]),
        }
        for _, row in kmeans_comparison.iterrows()
    ]

    k2_summary = read_csv(K2_SUMMARY_PATH)
    k3_summary = read_csv(K3_SUMMARY_PATH)

    source_keywords = count_values(posts["源关键词"], 18)
    account_types = count_values(features["账号类型"])
    regions = count_values(features["地域类型"])
    verification = count_values(features["认证状态"])
    province_series = features["IP"].astype(str).map(lambda value: value.split()[0] if value.strip() else "未知")
    provinces = count_values(province_series, 20)
    screening_reasons = count_values(all_screening_reasons, 12)
    screening_statuses = count_values(all_screening_statuses)
    evidence_counts = {}
    for label, column in {
        "强关联证据": "强关联证据",
        "地域证据": "地域证据",
        "民族证据": "民族证据",
        "文化证据": "文化证据",
    }.items():
        counter = Counter()
        for value in posts[column].astype(str):
            for token in value.split("|"):
                if token.strip():
                    counter[token.strip()] += 1
        evidence_counts[label] = [{"name": name, "value": int(value)} for name, value in counter.most_common(15)]

    data = {
        "meta": {
            "title": "海南民族文旅社交网络分析系统",
            "subtitle": "微博历史数据快照 · 数据筛选、用户聚类与关系网络",
            "studyDefinition": "参与海南黎族、苗族文化及相关民族文化旅游话题传播的微博用户；不据此推断用户真实民族身份。",
            "dateRange": {
                "start": valid_dates.min().strftime("%Y-%m-%d") if not valid_dates.empty else "",
                "end": valid_dates.max().strftime("%Y-%m-%d") if not valid_dates.empty else "",
            },
        },
        "stats": {
            "rawRows": int(screening_summary["原始采集行数"]),
            "deduplicatedPosts": int(screening_summary["去重后微博数"]),
            "candidatePosts": int(screening_summary["候选微博数"]),
            "retainedPosts": int(screening_summary["自动保留微博数"]),
            "pendingPosts": int(screening_summary["待人工复核微博数"]),
            "candidateUsers": int(screening_summary["候选用户数"]),
            "coreUsers": int(modeling_summary["核心用户数"]),
            "outsideEdges": int(modeling_summary["核心用户对外有向边数"]),
            "internalEdges": int(modeling_summary["核心用户内部有向边数"]),
            "connectedUsers": int(modeling_summary["核心图非孤立用户数"]),
            "isolatedUsers": int(modeling_summary["核心图孤立用户数"]),
            "largestComponent": int(modeling_summary["最大连通分量规模"]),
            "reciprocalEdges": int(modeling_summary["核心内部互惠有向边数"]),
        },
        "screeningFunnel": [
            {"name": "原始采集记录", "value": int(screening_summary["原始采集行数"])},
            {"name": "去重微博", "value": int(screening_summary["去重后微博数"])},
            {"name": "候选微博", "value": int(screening_summary["候选微博数"])},
            {"name": "自动保留微博", "value": int(screening_summary["自动保留微博数"])},
            {"name": "核心用户", "value": int(modeling_summary["核心用户数"])},
        ],
        "topics": [{"name": name, "value": int(value)} for name, value in topics.most_common()],
        "sourceKeywords": source_keywords,
        "accountTypes": account_types,
        "regions": regions,
        "provinces": provinces,
        "verification": verification,
        "yearly": [{"name": str(year), "value": int(value)} for year, value in yearly.items()],
        "monthly": [{"name": str(period), "value": int(value)} for period, value in monthly.items()],
        "topPosts": [post_record(row) for _, row in top_posts.iterrows()],
        "contentAnalytics": {
            "topicYears": topic_year_rows,
            "keywordTopics": keyword_topic_rows,
            "hashtags": [{"name": name, "value": int(value)} for name, value in hashtag_counts.most_common(25)],
            "topicCooccurrence": topic_cooccurrence,
            "topPostsByMetric": top_posts_by_metric,
            "sankey": {"nodes": sankey_nodes, "links": sankey_links},
        },
        "clusterModels": {
            "k2": {
                "names": K2_NAMES,
                "profiles": cluster_profiles(k2_summary, K2_NAMES),
                "points": assignment_points(k2, K2_NAMES),
                "accountComposition": composition(k2, "账号类型"),
            },
            "k3": {
                "names": K3_NAMES,
                "profiles": cluster_profiles(k3_summary, K3_NAMES),
                "points": assignment_points(k3, K3_NAMES),
                "accountComposition": composition(k3, "账号类型"),
                "benchmarks": cluster_benchmarks,
                "topicComposition": cluster_topic_rows,
                "boxplots": cluster_boxplots,
                "representatives": representative_users,
                "topPosts": cluster_posts,
            },
            "metrics": k_metric_rows,
            "comparison": model_rows,
        },
        "users": users,
        "allPosts": all_post_records,
        "userPosts": user_posts,
        "network": {
            "nodes": network_nodes,
            "edges": network_edges,
            "clusterFlows": cluster_flows,
            "rankings": network_rankings,
        },
        "dataQuality": {
            "statuses": screening_statuses,
            "reasons": screening_reasons,
            "evidence": evidence_counts,
        },
        "screeningAudit": {
            "outcomes": [
                {"name": "自动保留-强关联", "value": int(posts["筛选状态"].eq("自动保留-强关联").sum())},
                {"name": "自动保留-组合条件", "value": int(posts["筛选状态"].eq("自动保留-组合条件").sum())},
                {"name": "待人工复核", "value": int(len(pending_posts))},
            ],
            "reasons": screening_reasons,
            "samples": audit_samples,
        },
        "files": [
            {"name": "related_weibo_posts.csv", "records": int(len(posts)), "purpose": "自动保留的主题相关微博"},
            {"name": "user_features.csv", "records": int(len(features)), "purpose": "核心用户110字段特征表"},
            {"name": "user_edges.csv", "records": int(modeling_summary["核心用户对外有向边数"]), "purpose": "核心用户对外互动关系"},
            {"name": "core_user_edges.csv", "records": int(len(edges)), "purpose": "核心用户内部关系网络"},
            {"name": "cluster_assignments.csv", "records": int(len(k3)), "purpose": "K=2与K=3用户聚类结果"},
        ],
        "notes": [
            "研究对象按话题参与行为界定，不推断用户真实民族身份。",
            "主题类别允许一条微博命中多个标签，因此主题计数之和会大于保留微博数。",
            "400条筛选验证样本为算法语义复核结果，并非两名人工独立标注，准确率仅作流程检查。",
            "核心用户内部网络较稀疏，关系图用于补充解释；主要结论来自用户属性、内容兴趣与全部对外互动特征。",
            "K=2的客观聚类指标更优；系统默认K=3用于形成更易解释的用户画像，两种结果均可切换查看。",
        ],
    }

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(json.dumps({"output": str(OUTPUT), "bytes": OUTPUT.stat().st_size, "users": len(users), "nodes": len(network_nodes)}, ensure_ascii=True))


if __name__ == "__main__":
    main()
