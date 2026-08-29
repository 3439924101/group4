from __future__ import annotations

import argparse
import json
import time
from itertools import combinations
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.cluster import AgglomerativeClustering, Birch, KMeans, SpectralClustering
from sklearn.metrics import adjusted_rand_score, calinski_harabasz_score, davies_bouldin_score, silhouette_score
from sklearn.mixture import GaussianMixture

from run_baseline_clustering import (
    RANDOM_STATE,
    configure_chinese_font,
    equal_view_matrix,
    prepare_features,
)


MODEL_NAMES = ["KMeans", "高斯混合GMM", "层次聚类Ward", "谱聚类", "Birch"]


def parse_args() -> argparse.Namespace:
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description="微博用户聚类多模型对照与三视图消融")
    parser.add_argument(
        "--input",
        type=Path,
        default=root / "outputs" / "modeling_tables_v2" / "user_features.csv",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=root / "outputs" / "model_comparison",
    )
    parser.add_argument("--stability-runs", type=int, default=5)
    parser.add_argument("--subsample-ratio", type=float, default=0.8)
    return parser.parse_args()


def fit_predict(model_name: str, matrix: np.ndarray, k: int, seed: int) -> np.ndarray:
    if model_name == "KMeans":
        return KMeans(n_clusters=k, n_init=50, random_state=seed).fit_predict(matrix)
    if model_name == "高斯混合GMM":
        return GaussianMixture(
            n_components=k,
            covariance_type="diag",
            n_init=10,
            max_iter=500,
            reg_covar=1e-5,
            random_state=seed,
        ).fit_predict(matrix)
    if model_name == "层次聚类Ward":
        return AgglomerativeClustering(n_clusters=k, linkage="ward").fit_predict(matrix)
    if model_name == "谱聚类":
        return SpectralClustering(
            n_clusters=k,
            affinity="nearest_neighbors",
            n_neighbors=min(20, len(matrix) - 1),
            assign_labels="kmeans",
            n_init=20,
            random_state=seed,
        ).fit_predict(matrix)
    if model_name == "Birch":
        return Birch(n_clusters=k, threshold=0.5).fit_predict(matrix)
    raise ValueError(f"Unknown model: {model_name}")


def subsample_stability(
    model_name: str,
    matrix: np.ndarray,
    k: int,
    runs: int,
    ratio: float,
) -> tuple[float, float]:
    fitted: list[tuple[np.ndarray, np.ndarray]] = []
    sample_size = max(k * 20, int(round(len(matrix) * ratio)))
    for offset in range(runs):
        seed = RANDOM_STATE + 1000 * k + offset
        rng = np.random.default_rng(seed)
        indices = np.sort(rng.choice(len(matrix), size=sample_size, replace=False))
        labels = fit_predict(model_name, matrix[indices], k, seed)
        fitted.append((indices, labels))

    scores = []
    for (left_indices, left_labels), (right_indices, right_labels) in combinations(fitted, 2):
        _, left_positions, right_positions = np.intersect1d(
            left_indices,
            right_indices,
            assume_unique=True,
            return_indices=True,
        )
        scores.append(adjusted_rand_score(left_labels[left_positions], right_labels[right_positions]))
    return float(np.mean(scores)), float(np.std(scores, ddof=0))


def evaluate(
    model_name: str,
    matrix: np.ndarray,
    k: int,
    stability_runs: int,
    subsample_ratio: float,
) -> dict[str, float | int | str]:
    started = time.perf_counter()
    labels = fit_predict(model_name, matrix, k, RANDOM_STATE)
    elapsed = time.perf_counter() - started
    sizes = np.bincount(labels, minlength=k)
    stability_mean, stability_std = subsample_stability(
        model_name,
        matrix,
        k,
        stability_runs,
        subsample_ratio,
    )
    return {
        "模型": model_name,
        "K": k,
        "轮廓系数": float(silhouette_score(matrix, labels)),
        "CH指数": float(calinski_harabasz_score(matrix, labels)),
        "DBI指数": float(davies_bouldin_score(matrix, labels)),
        "子采样稳定性ARI均值": stability_mean,
        "子采样稳定性ARI标准差": stability_std,
        "最小簇规模": int(sizes.min()),
        "最小簇占比": float(sizes.min() / len(labels)),
        "最大簇规模": int(sizes.max()),
        "完整数据拟合秒数": float(elapsed),
    }


def add_score_and_rank(data: pd.DataFrame, group_column: str) -> pd.DataFrame:
    result = data.copy()
    result["综合得分"] = np.nan
    result["综合排名"] = np.nan
    for _, indices in result.groupby(group_column).groups.items():
        subset = result.loc[indices]
        components = []
        for column, higher_is_better in [
            ("轮廓系数", True),
            ("CH指数", True),
            ("DBI指数", False),
            ("子采样稳定性ARI均值", True),
            ("最小簇占比", True),
        ]:
            values = subset[column].astype(float)
            span = values.max() - values.min()
            normalized = (values - values.min()) / span if span > 0 else pd.Series(1.0, index=values.index)
            components.append(normalized if higher_is_better else 1.0 - normalized)
        score = 0.30 * components[0] + 0.20 * components[1] + 0.15 * components[2] + 0.25 * components[3] + 0.10 * components[4]
        result.loc[indices, "综合得分"] = score
        result.loc[indices, "综合排名"] = score.rank(method="min", ascending=False)
    result["综合排名"] = result["综合排名"].astype(int)
    return result


def make_model_plot(data: pd.DataFrame, output_path: Path) -> None:
    configure_chinese_font()
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.2), constrained_layout=True)
    palette = ["#2F7D75", "#3E6E9E", "#B56A3B", "#7A5C9E", "#6B8E3D"]
    for axis, k in zip(axes, [2, 3]):
        subset = data[data["K"].eq(k)].sort_values("综合排名")
        bars = axis.barh(subset["模型"], subset["综合得分"], color=palette[: len(subset)])
        axis.bar_label(bars, fmt="%.3f", padding=3, fontsize=9)
        axis.invert_yaxis()
        axis.set_xlim(0, max(1.05, float(subset["综合得分"].max()) + 0.12))
        axis.set_title(f"K={k} 多模型综合比较", fontsize=13, fontweight="bold")
        axis.set_xlabel("综合得分（仅用于同一K内比较）")
        axis.grid(axis="x", alpha=0.2)
    fig.savefig(output_path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def make_ablation_plot(data: pd.DataFrame, output_path: Path) -> None:
    configure_chinese_font()
    subset = data[data["K"].eq(2)].sort_values("综合排名")
    fig, axis = plt.subplots(figsize=(10, 6), constrained_layout=True)
    colors = ["#2F7D75" if name == "三视图等权" else "#8AA7A4" for name in subset["特征方案"]]
    bars = axis.barh(subset["特征方案"], subset["综合得分"], color=colors)
    axis.bar_label(bars, fmt="%.3f", padding=3, fontsize=9)
    axis.invert_yaxis()
    axis.set_title("K=2 三视图特征消融", fontsize=14, fontweight="bold")
    axis.set_xlabel("综合得分（仅用于本图方案间比较）")
    axis.grid(axis="x", alpha=0.2)
    fig.savefig(output_path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    data = pd.read_csv(args.input, dtype={"用户ID": str}, encoding="utf-8-sig", low_memory=False).fillna("")
    feature_groups, matrices = prepare_features(data)

    main_matrix = equal_view_matrix(matrices, ["用户属性", "内容兴趣", "互动行为"])
    comparison_rows = []
    for k in [2, 3]:
        for model_name in MODEL_NAMES:
            comparison_rows.append(
                evaluate(
                    model_name,
                    main_matrix,
                    k,
                    args.stability_runs,
                    args.subsample_ratio,
                )
            )
    comparison = add_score_and_rank(pd.DataFrame(comparison_rows), "K")

    ablation_views = {
        "属性单视图": ["用户属性"],
        "内容单视图": ["内容兴趣"],
        "互动单视图": ["互动行为"],
        "属性+内容": ["用户属性", "内容兴趣"],
        "属性+互动": ["用户属性", "互动行为"],
        "内容+互动": ["内容兴趣", "互动行为"],
        "三视图等权": ["用户属性", "内容兴趣", "互动行为"],
        "三视图+核心网络": ["用户属性", "内容兴趣", "互动行为", "核心网络"],
    }
    ablation_rows = []
    for k in [2, 3]:
        for feature_name, view_names in ablation_views.items():
            matrix = equal_view_matrix(matrices, view_names)
            row = evaluate("KMeans", matrix, k, args.stability_runs, args.subsample_ratio)
            row["特征方案"] = feature_name
            row["视图数量"] = len(view_names)
            ablation_rows.append(row)
    ablation = add_score_and_rank(pd.DataFrame(ablation_rows), "K")

    comparison = comparison.sort_values(["K", "综合排名", "模型"]).reset_index(drop=True)
    ablation = ablation.sort_values(["K", "综合排名", "特征方案"]).reset_index(drop=True)
    comparison.to_csv(args.output_dir / "model_comparison.csv", index=False, encoding="utf-8-sig")
    ablation.to_csv(args.output_dir / "view_ablation.csv", index=False, encoding="utf-8-sig")
    make_model_plot(comparison, args.output_dir / "model_comparison.png")
    make_ablation_plot(ablation, args.output_dir / "view_ablation_k2.png")

    best_models = {
        str(k): comparison[comparison["K"].eq(k)].sort_values("综合排名").iloc[0]["模型"]
        for k in [2, 3]
    }
    best_features = {
        str(k): ablation[ablation["K"].eq(k)].sort_values("综合排名").iloc[0]["特征方案"]
        for k in [2, 3]
    }
    summary = {
        "用户数": int(len(data)),
        "比较模型": MODEL_NAMES,
        "比较K": [2, 3],
        "子采样稳定性设置": {
            "重复次数": args.stability_runs,
            "每次保留比例": args.subsample_ratio,
            "定义": "不同80%子样本重叠用户之间的ARI均值",
        },
        "各K最佳模型": best_models,
        "各K最佳特征方案": best_features,
        "特征数量": {name: len(columns) for name, columns in feature_groups.items()},
        "注意": "综合得分只用于同一K或同一消融组内排序，不是可跨实验解释的绝对指标。",
    }
    (args.output_dir / "experiment_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
