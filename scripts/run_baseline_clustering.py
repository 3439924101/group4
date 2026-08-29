from __future__ import annotations

import argparse
import json
import math
from itertools import combinations
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib import font_manager
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import (
    adjusted_rand_score,
    calinski_harabasz_score,
    davies_bouldin_score,
    silhouette_score,
)
from sklearn.preprocessing import StandardScaler


RANDOM_STATE = 20260829

ATTRIBUTE_FEATURES = [
    "log1p_粉丝数", "log1p_关注数", "log1p_微博数", "认证标记",
    "地域类型_海南", "地域类型_其他国内", "地域类型_海外", "地域类型_未知其他",
    "账号类型_媒体政府文化机构", "账号类型_旅游内容创作者", "账号类型_美食生活创作者",
    "账号类型_娱乐兴趣账号", "账号类型_其他认证账号", "账号类型_普通未认证用户",
]

CONTENT_FEATURES = [
    "log1p_自动保留微博数", "涉及主题类别数", "民族节庆占比", "非遗技艺占比", "民族饮食占比",
    "民族文化景点占比", "民族歌舞民俗占比", "log1p_平均每条获赞", "log1p_平均每条评论",
    "log1p_平均每条转发", "log1p_相关活跃跨度天数",
]

INTERACTION_FEATURES = [
    "log1p_互动记录数", "log1p_互动对象数", "log1p_加权互动总和", "点赞记录占比", "评论记录占比",
    "转发记录占比", "log1p_外围互动对象数", "核心互动对象占比", "核心关系记录占比",
    "log1p_被核心用户互动记录数", "log1p_核心互动来源数", "log1p_被互动强度总和",
]

NETWORK_FEATURES = [
    "log1p_核心图出度", "log1p_核心图入度", "log1p_核心图总邻居数", "log1p_核心图加权出度",
    "log1p_核心图加权入度", "核心图PageRank", "核心图局部聚类系数", "核心图互惠率",
    "log1p_核心图连通分量规模", "核心图孤立标记",
]

PROFILE_COLUMNS = [
    "粉丝数", "关注数", "微博数", "自动保留微博数", "涉及主题类别数", "民族节庆占比", "非遗技艺占比",
    "民族饮食占比", "民族文化景点占比", "民族歌舞民俗占比", "平均每条获赞", "平均每条评论",
    "平均每条转发", "互动记录数", "互动对象数", "加权互动总和", "外围互动对象数", "核心互动对象占比",
    "被核心用户互动记录数", "核心图总邻居数", "核心图PageRank", "核心图孤立标记",
]


def parse_args() -> argparse.Namespace:
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description="海南民族文化微博用户KMeans基线聚类")
    parser.add_argument(
        "--input",
        type=Path,
        default=root / "outputs" / "modeling_tables_v2" / "user_features.csv",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=root / "outputs" / "baseline_clustering",
    )
    parser.add_argument(
        "--k",
        type=int,
        choices=range(2, 9),
        help="指定最终输出的聚类数量；不指定时采用综合指标得分最高的K。",
    )
    return parser.parse_args()


def configure_chinese_font() -> None:
    candidates = [
        Path(r"C:\Windows\Fonts\msyh.ttc"),
        Path(r"C:\Windows\Fonts\simhei.ttf"),
        Path(r"C:\Windows\Fonts\simsun.ttc"),
    ]
    for path in candidates:
        if path.exists():
            prop = font_manager.FontProperties(fname=str(path))
            plt.rcParams["font.family"] = prop.get_name()
            break
    plt.rcParams["axes.unicode_minus"] = False


def prepare_features(data: pd.DataFrame) -> tuple[dict[str, list[str]], dict[str, np.ndarray]]:
    data["log1p_自动保留微博数"] = np.log1p(
        pd.to_numeric(data["自动保留微博数"], errors="coerce").fillna(0).clip(lower=0)
    )
    data["log1p_相关活跃跨度天数"] = np.log1p(
        pd.to_numeric(data["相关活跃跨度天数"], errors="coerce").fillna(0).clip(lower=0)
    )
    data["log1p_核心图连通分量规模"] = np.log1p(
        pd.to_numeric(data["核心图连通分量规模"], errors="coerce").fillna(0).clip(lower=0)
    )

    feature_groups = {
        "用户属性": ATTRIBUTE_FEATURES,
        "内容兴趣": CONTENT_FEATURES,
        "互动行为": INTERACTION_FEATURES,
        "核心网络": NETWORK_FEATURES,
    }
    missing = [column for columns in feature_groups.values() for column in columns if column not in data.columns]
    if missing:
        raise ValueError(f"Missing required feature columns: {missing}")

    matrices: dict[str, np.ndarray] = {}
    cleaned_groups: dict[str, list[str]] = {}
    for name, columns in feature_groups.items():
        frame = data[columns].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan).fillna(0.0)
        non_constant = [column for column in columns if frame[column].nunique(dropna=False) > 1]
        cleaned_groups[name] = non_constant
        matrices[name] = StandardScaler().fit_transform(frame[non_constant])
    return cleaned_groups, matrices


def equal_view_matrix(matrices: dict[str, np.ndarray], names: list[str]) -> np.ndarray:
    blocks = [matrices[name] / math.sqrt(matrices[name].shape[1]) for name in names]
    return np.concatenate(blocks, axis=1)


def stability_score(matrix: np.ndarray, k: int, seeds: list[int]) -> float:
    label_sets = [
        KMeans(n_clusters=k, n_init=20, random_state=seed).fit_predict(matrix)
        for seed in seeds
    ]
    scores = [adjusted_rand_score(label_sets[left], label_sets[right]) for left, right in combinations(range(len(seeds)), 2)]
    return float(np.mean(scores)) if scores else 1.0


def evaluate_variant(name: str, matrix: np.ndarray, k_values: range) -> list[dict[str, float | int | str]]:
    rows: list[dict[str, float | int | str]] = []
    seeds = [RANDOM_STATE + offset for offset in range(6)]
    for k in k_values:
        model = KMeans(n_clusters=k, n_init=50, random_state=RANDOM_STATE)
        labels = model.fit_predict(matrix)
        sizes = np.bincount(labels, minlength=k)
        rows.append(
            {
                "方案": name,
                "K": k,
                "轮廓系数": float(silhouette_score(matrix, labels)),
                "CH指数": float(calinski_harabasz_score(matrix, labels)),
                "DBI指数": float(davies_bouldin_score(matrix, labels)),
                "稳定性ARI": stability_score(matrix, k, seeds),
                "最小簇规模": int(sizes.min()),
                "最小簇占比": float(sizes.min() / len(labels)),
                "惯性": float(model.inertia_),
            }
        )
    return rows


def add_composite_score(metrics: pd.DataFrame, variant: str) -> pd.DataFrame:
    result = metrics.copy()
    result["综合得分"] = np.nan
    selected = result["方案"].eq(variant)
    subset = result.loc[selected].copy()
    components = []
    for column, higher_is_better in [
        ("轮廓系数", True), ("CH指数", True), ("DBI指数", False), ("稳定性ARI", True), ("最小簇占比", True),
    ]:
        values = subset[column].astype(float)
        span = values.max() - values.min()
        normalized = (values - values.min()) / span if span > 0 else pd.Series(1.0, index=values.index)
        if not higher_is_better:
            normalized = 1.0 - normalized
        components.append(normalized)
    score = 0.28 * components[0] + 0.22 * components[1] + 0.18 * components[2] + 0.22 * components[3] + 0.10 * components[4]
    result.loc[selected, "综合得分"] = score
    return result


def canonical_labels(raw_labels: np.ndarray) -> tuple[np.ndarray, dict[int, int]]:
    sizes = pd.Series(raw_labels).value_counts().sort_values(ascending=False)
    mapping = {int(old): index + 1 for index, old in enumerate(sizes.index)}
    return np.array([mapping[int(label)] for label in raw_labels]), mapping


def dominant_value(series: pd.Series) -> str:
    values = series.fillna("").astype(str)
    values = values[values.ne("")]
    return values.value_counts().index[0] if not values.empty else ""


def build_cluster_summary(data: pd.DataFrame, labels: np.ndarray) -> pd.DataFrame:
    working = data.copy()
    working["聚类编号"] = labels
    rows = []
    topic_columns = ["民族节庆占比", "非遗技艺占比", "民族饮食占比", "民族文化景点占比", "民族歌舞民俗占比"]
    for cluster_id, group in working.groupby("聚类编号", sort=True):
        topic_means = group[topic_columns].apply(pd.to_numeric, errors="coerce").mean()
        rows.append(
            {
                "聚类编号": int(cluster_id),
                "用户数": int(len(group)),
                "用户占比": float(len(group) / len(working)),
                "主要账号类型": dominant_value(group["账号类型"]),
                "主要地域类型": dominant_value(group["地域类型"]),
                "主导内容主题": topic_means.idxmax().replace("占比", ""),
                "粉丝数中位数": float(pd.to_numeric(group["粉丝数"], errors="coerce").median()),
                "相关微博数均值": float(pd.to_numeric(group["自动保留微博数"], errors="coerce").mean()),
                "主题类别数均值": float(pd.to_numeric(group["涉及主题类别数"], errors="coerce").mean()),
                "平均每条获赞中位数": float(pd.to_numeric(group["平均每条获赞"], errors="coerce").median()),
                "互动记录数中位数": float(pd.to_numeric(group["互动记录数"], errors="coerce").median()),
                "互动对象数中位数": float(pd.to_numeric(group["互动对象数"], errors="coerce").median()),
                "加权互动总和中位数": float(pd.to_numeric(group["加权互动总和"], errors="coerce").median()),
                "核心网络非孤立占比": float(1 - pd.to_numeric(group["核心图孤立标记"], errors="coerce").mean()),
            }
        )
    return pd.DataFrame(rows)


def build_profiles(data: pd.DataFrame, labels: np.ndarray) -> tuple[pd.DataFrame, pd.DataFrame]:
    working = data.copy()
    working["聚类编号"] = labels
    numeric = working[PROFILE_COLUMNS].apply(pd.to_numeric, errors="coerce").fillna(0.0)
    overall_mean = numeric.mean()
    overall_std = numeric.std(ddof=0).replace(0, 1.0)
    long_rows = []
    wide_rows = []
    for cluster_id, indices in working.groupby("聚类编号").groups.items():
        means = numeric.loc[indices].mean()
        row = {"聚类编号": int(cluster_id)}
        for feature in PROFILE_COLUMNS:
            z = float((means[feature] - overall_mean[feature]) / overall_std[feature])
            long_rows.append(
                {
                    "聚类编号": int(cluster_id),
                    "指标": feature,
                    "聚类均值": float(means[feature]),
                    "总体均值": float(overall_mean[feature]),
                    "差异Z值": z,
                }
            )
            row[feature] = float(means[feature])
        wide_rows.append(row)
    return pd.DataFrame(long_rows), pd.DataFrame(wide_rows)


def make_metric_plot(metrics: pd.DataFrame, best_k: int, output_path: Path) -> None:
    subset = metrics[metrics["方案"].eq("三视图等权")].sort_values("K")
    fig, axes = plt.subplots(2, 2, figsize=(11, 7.5), constrained_layout=True)
    items = [
        ("轮廓系数", "越高越好", "#2F7D75"),
        ("CH指数", "越高越好", "#3E6E9E"),
        ("DBI指数", "越低越好", "#B56A3B"),
        ("稳定性ARI", "越高越好", "#7A5C9E"),
    ]
    for axis, (column, subtitle, color) in zip(axes.flat, items):
        axis.plot(subset["K"], subset[column], marker="o", linewidth=2, color=color)
        best_value = subset.loc[subset["K"].eq(best_k), column].iloc[0]
        axis.scatter([best_k], [best_value], s=90, color="#C43D3D", zorder=5)
        axis.set_title(f"{column}（{subtitle}）", fontsize=12)
        axis.set_xlabel("聚类数量 K")
        axis.grid(alpha=0.22)
    fig.suptitle("KMeans基线：聚类数量选择", fontsize=16, fontweight="bold")
    fig.savefig(output_path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def make_pca_plot(coords: np.ndarray, labels: np.ndarray, centers: np.ndarray, output_path: Path) -> None:
    fig, axis = plt.subplots(figsize=(10, 7.2), constrained_layout=True)
    palette = ["#2F7D75", "#3E6E9E", "#B56A3B", "#7A5C9E", "#C34F5A", "#6B8E3D", "#8B6F47", "#4F7C8A"]
    for cluster_id in sorted(np.unique(labels)):
        selected = labels == cluster_id
        axis.scatter(
            coords[selected, 0], coords[selected, 1], s=18, alpha=0.58,
            color=palette[(cluster_id - 1) % len(palette)], label=f"群体{cluster_id}（n={selected.sum()}）",
        )
    axis.scatter(centers[:, 0], centers[:, 1], marker="X", s=180, color="#202020", edgecolor="white", linewidth=1.2, label="聚类中心")
    axis.axhline(0, color="#B0BEC5", linewidth=0.8)
    axis.axvline(0, color="#B0BEC5", linewidth=0.8)
    axis.set_title("用户聚类二维投影（PCA，仅用于展示）", fontsize=15, fontweight="bold")
    axis.set_xlabel("第一主成分")
    axis.set_ylabel("第二主成分")
    axis.legend(frameon=False, ncol=2)
    axis.grid(alpha=0.16)
    fig.savefig(output_path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def make_cluster_size_plot(summary: pd.DataFrame, output_path: Path) -> None:
    fig, axis = plt.subplots(figsize=(9, 5.5), constrained_layout=True)
    colors = ["#2F7D75", "#3E6E9E", "#B56A3B", "#7A5C9E", "#C34F5A", "#6B8E3D", "#8B6F47", "#4F7C8A"]
    bars = axis.bar(summary["聚类编号"].astype(str), summary["用户数"], color=colors[: len(summary)])
    axis.bar_label(bars, padding=3)
    axis.set_title("各用户群体规模", fontsize=15, fontweight="bold")
    axis.set_xlabel("聚类编号")
    axis.set_ylabel("用户数")
    axis.grid(axis="y", alpha=0.2)
    fig.savefig(output_path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    configure_chinese_font()

    data = pd.read_csv(args.input, dtype={"用户ID": str}, encoding="utf-8-sig", low_memory=False).fillna("")
    feature_groups, view_matrices = prepare_features(data)

    three_names = ["用户属性", "内容兴趣", "互动行为"]
    all_main_features = [column for name in three_names for column in feature_groups[name]]
    direct_raw = data[all_main_features].apply(pd.to_numeric, errors="coerce").fillna(0.0)
    variants = {
        "属性单视图": view_matrices["用户属性"],
        "内容单视图": view_matrices["内容兴趣"],
        "互动单视图": view_matrices["互动行为"],
        "三视图直接拼接": StandardScaler().fit_transform(direct_raw),
        "三视图等权": equal_view_matrix(view_matrices, three_names),
        "三视图等权+核心网络": equal_view_matrix(view_matrices, three_names + ["核心网络"]),
    }

    metric_rows = []
    for name, matrix in variants.items():
        metric_rows.extend(evaluate_variant(name, matrix, range(2, 9)))
    metrics = add_composite_score(pd.DataFrame(metric_rows), "三视图等权")
    best_row = metrics[metrics["方案"].eq("三视图等权")].sort_values("综合得分", ascending=False).iloc[0]
    objective_best_k = int(best_row["K"])
    best_k = args.k if args.k is not None else objective_best_k

    final_matrix = variants["三视图等权"]
    final_model = KMeans(n_clusters=best_k, n_init=100, random_state=RANDOM_STATE)
    raw_labels = final_model.fit_predict(final_matrix)
    labels, mapping = canonical_labels(raw_labels)
    remapped_centers = np.vstack([final_model.cluster_centers_[old] for old, new in sorted(mapping.items(), key=lambda item: item[1])])

    pca = PCA(n_components=2, random_state=RANDOM_STATE)
    coords = pca.fit_transform(final_matrix)
    center_coords = pca.transform(remapped_centers)
    distances = np.linalg.norm(final_matrix - final_model.cluster_centers_[raw_labels], axis=1)

    assignments = data[
        ["用户ID", "数据昵称", "样本层级", "账号类型", "认证状态", "地域类型", "IP", "自动保留微博数", "涉及主题类别数"]
    ].copy()
    assignments["聚类编号"] = labels
    assignments["到聚类中心距离"] = distances
    assignments["PCA1"] = coords[:, 0]
    assignments["PCA2"] = coords[:, 1]

    cluster_summary = build_cluster_summary(data, labels)
    profile_long, profile_wide = build_profiles(data, labels)
    representatives = (
        assignments.sort_values(["聚类编号", "到聚类中心距离"])
        .groupby("聚类编号", as_index=False, group_keys=False)
        .head(10)
        .copy()
    )
    representatives["群体内代表顺序"] = representatives.groupby("聚类编号").cumcount() + 1

    metrics.to_csv(args.output_dir / "kmeans_metrics.csv", index=False, encoding="utf-8-sig")
    assignments.to_csv(args.output_dir / "cluster_assignments.csv", index=False, encoding="utf-8-sig")
    cluster_summary.to_csv(args.output_dir / "cluster_summary.csv", index=False, encoding="utf-8-sig")
    profile_long.to_csv(args.output_dir / "cluster_profiles_long.csv", index=False, encoding="utf-8-sig")
    profile_wide.to_csv(args.output_dir / "cluster_profiles_wide.csv", index=False, encoding="utf-8-sig")
    representatives.to_csv(args.output_dir / "representative_users.csv", index=False, encoding="utf-8-sig")

    (args.output_dir / "selected_features.json").write_text(
        json.dumps(feature_groups, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    make_metric_plot(metrics, best_k, args.output_dir / "k_selection_metrics.png")
    make_pca_plot(coords, labels, center_coords, args.output_dir / "pca_clusters.png")
    make_cluster_size_plot(cluster_summary, args.output_dir / "cluster_sizes.png")

    chosen_metrics = metrics[(metrics["方案"].eq("三视图等权")) & (metrics["K"].eq(best_k))].iloc[0]
    summary = {
        "用户数": int(len(data)),
        "主模型": "三视图等权标准化 + KMeans",
        "用户属性特征数": len(feature_groups["用户属性"]),
        "内容兴趣特征数": len(feature_groups["内容兴趣"]),
        "互动行为特征数": len(feature_groups["互动行为"]),
        "核心网络特征数": len(feature_groups["核心网络"]),
        "客观指标推荐K": objective_best_k,
        "最终采用K": best_k,
        "轮廓系数": float(chosen_metrics["轮廓系数"]),
        "CH指数": float(chosen_metrics["CH指数"]),
        "DBI指数": float(chosen_metrics["DBI指数"]),
        "稳定性ARI": float(chosen_metrics["稳定性ARI"]),
        "最小簇占比": float(chosen_metrics["最小簇占比"]),
        "PCA解释方差": [float(value) for value in pca.explained_variance_ratio_],
        "聚类规模": {
            str(int(cluster_id)): int(user_count)
            for cluster_id, user_count in zip(
                cluster_summary["聚类编号"], cluster_summary["用户数"]
            )
        },
        "说明": (
            "核心网络稀疏，未进入主模型，仅作为补充消融方案。"
            + ("" if best_k == objective_best_k else " 当前结果为兼顾研究解释性的指定K方案。")
        ),
    }
    (args.output_dir / "baseline_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
