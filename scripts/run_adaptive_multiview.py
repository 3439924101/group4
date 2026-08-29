from __future__ import annotations

import argparse
import json
from itertools import combinations
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, calinski_harabasz_score, davies_bouldin_score, silhouette_score

from run_baseline_clustering import RANDOM_STATE, configure_chinese_font, equal_view_matrix, prepare_features


VIEW_NAMES = ["用户属性", "内容兴趣", "互动行为"]


def parse_args() -> argparse.Namespace:
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description="自适应加权多视图KMeans候选方法")
    parser.add_argument(
        "--input",
        type=Path,
        default=root / "outputs" / "modeling_tables_v2" / "user_features.csv",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=root / "outputs" / "adaptive_multiview",
    )
    parser.add_argument("--n-init", type=int, default=20)
    parser.add_argument("--max-iter", type=int, default=100)
    parser.add_argument("--stability-runs", type=int, default=5)
    parser.add_argument("--subsample-ratio", type=float, default=0.8)
    return parser.parse_args()


def centers_from_labels(view: np.ndarray, labels: np.ndarray, k: int) -> np.ndarray:
    return np.vstack([view[labels == cluster].mean(axis=0) for cluster in range(k)])


def weighted_embedding(views: list[np.ndarray], weights: np.ndarray, gamma: float) -> np.ndarray:
    blocks = [
        view * np.sqrt((weights[index] ** gamma) / view.shape[1])
        for index, view in enumerate(views)
    ]
    return np.concatenate(blocks, axis=1)


def fit_adaptive_multiview(
    views: list[np.ndarray],
    k: int,
    gamma: float,
    seed: int,
    n_init: int,
    max_iter: int,
) -> tuple[np.ndarray, np.ndarray, float, int]:
    if gamma <= 1:
        raise ValueError("gamma must be greater than 1")
    equal_matrix = equal_view_matrix(
        {name: view for name, view in zip(VIEW_NAMES, views)},
        VIEW_NAMES,
    )
    best: tuple[np.ndarray, np.ndarray, float, int] | None = None

    for init in range(n_init):
        labels = KMeans(
            n_clusters=k,
            n_init=1,
            random_state=seed + init,
        ).fit_predict(equal_matrix)
        weights = np.full(len(views), 1.0 / len(views))

        for iteration in range(1, max_iter + 1):
            centers = [centers_from_labels(view, labels, k) for view in views]
            dispersions = np.array([
                np.mean(np.sum((view - center[labels]) ** 2, axis=1) / view.shape[1])
                for view, center in zip(views, centers)
            ])
            inverse = np.maximum(dispersions, 1e-12) ** (-1.0 / (gamma - 1.0))
            new_weights = inverse / inverse.sum()

            total_distances = np.zeros((len(labels), k), dtype=float)
            for view_index, (view, center) in enumerate(zip(views, centers)):
                distances = np.mean((view[:, None, :] - center[None, :, :]) ** 2, axis=2)
                total_distances += (new_weights[view_index] ** gamma) * distances
            new_labels = total_distances.argmin(axis=1)

            missing = sorted(set(range(k)) - set(np.unique(new_labels)))
            if missing:
                nearest_cost = total_distances[np.arange(len(new_labels)), new_labels]
                candidates = list(np.argsort(nearest_cost)[::-1])
                used = set()
                for cluster in missing:
                    index = next(candidate for candidate in candidates if candidate not in used)
                    used.add(index)
                    new_labels[index] = cluster

            converged = np.array_equal(new_labels, labels) and np.allclose(new_weights, weights, atol=1e-7)
            labels, weights = new_labels, new_weights
            if converged:
                break

        centers = [centers_from_labels(view, labels, k) for view in views]
        dispersions = np.array([
            np.mean(np.sum((view - center[labels]) ** 2, axis=1) / view.shape[1])
            for view, center in zip(views, centers)
        ])
        objective = float(np.sum((weights ** gamma) * dispersions))
        candidate = (labels.copy(), weights.copy(), objective, iteration)
        if best is None or objective < best[2]:
            best = candidate

    if best is None:
        raise RuntimeError("Adaptive multi-view clustering did not produce a solution")
    return best


def label_metrics(
    labels: np.ndarray,
    model_matrix: np.ndarray,
    equal_matrix: np.ndarray,
    views: list[np.ndarray],
) -> dict[str, float | int]:
    k = len(np.unique(labels))
    sizes = np.bincount(labels, minlength=k)
    view_silhouettes = [silhouette_score(view, labels) for view in views]
    return {
        "模型空间轮廓系数": float(silhouette_score(model_matrix, labels)),
        "等权共同空间轮廓系数": float(silhouette_score(equal_matrix, labels)),
        "平均单视图轮廓系数": float(np.mean(view_silhouettes)),
        "属性视图轮廓系数": float(view_silhouettes[0]),
        "内容视图轮廓系数": float(view_silhouettes[1]),
        "互动视图轮廓系数": float(view_silhouettes[2]),
        "模型空间CH指数": float(calinski_harabasz_score(model_matrix, labels)),
        "模型空间DBI指数": float(davies_bouldin_score(model_matrix, labels)),
        "最小簇规模": int(sizes.min()),
        "最小簇占比": float(sizes.min() / len(labels)),
    }


def adaptive_subsample_stability(
    views: list[np.ndarray],
    k: int,
    gamma: float,
    runs: int,
    ratio: float,
    n_init: int,
    max_iter: int,
) -> tuple[float, float]:
    fitted = []
    sample_size = int(round(len(views[0]) * ratio))
    for offset in range(runs):
        seed = RANDOM_STATE + 1000 * k + offset
        rng = np.random.default_rng(seed)
        indices = np.sort(rng.choice(len(views[0]), size=sample_size, replace=False))
        subset_views = [view[indices] for view in views]
        labels, _, _, _ = fit_adaptive_multiview(
            subset_views,
            k,
            gamma,
            seed,
            max(8, n_init // 2),
            max_iter,
        )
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


def baseline_labels(
    method: str,
    views: list[np.ndarray],
    equal_matrix: np.ndarray,
    k: int,
    seed: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    if method == "等权KMeans":
        labels = KMeans(n_clusters=k, n_init=100, random_state=seed).fit_predict(equal_matrix)
        weights = np.full(3, 1 / 3)
        return labels, equal_matrix, weights
    if method == "互动单视图KMeans":
        labels = KMeans(n_clusters=k, n_init=100, random_state=seed).fit_predict(views[2])
        return labels, views[2], np.array([0.0, 0.0, 1.0])
    raise ValueError(method)


def baseline_stability(
    method: str,
    views: list[np.ndarray],
    k: int,
    runs: int,
    ratio: float,
) -> tuple[float, float]:
    fitted = []
    sample_size = int(round(len(views[0]) * ratio))
    for offset in range(runs):
        seed = RANDOM_STATE + 1000 * k + offset
        rng = np.random.default_rng(seed)
        indices = np.sort(rng.choice(len(views[0]), size=sample_size, replace=False))
        subset_views = [view[indices] for view in views]
        equal_subset = equal_view_matrix(
            {name: view for name, view in zip(VIEW_NAMES, subset_views)},
            VIEW_NAMES,
        )
        labels, _, _ = baseline_labels(method, subset_views, equal_subset, k, seed)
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


def add_validation_rank(results: pd.DataFrame) -> pd.DataFrame:
    ranked = results.copy()
    ranked["验证综合得分"] = np.nan
    ranked["验证排名"] = np.nan
    for _, indices in ranked.groupby("K").groups.items():
        subset = ranked.loc[indices]
        components = []
        for column in ["等权共同空间轮廓系数", "平均单视图轮廓系数", "子采样稳定性ARI均值", "最小簇占比"]:
            values = subset[column].astype(float)
            span = values.max() - values.min()
            components.append((values - values.min()) / span if span > 0 else pd.Series(1.0, index=values.index))
        score = 0.30 * components[0] + 0.30 * components[1] + 0.30 * components[2] + 0.10 * components[3]
        ranked.loc[indices, "验证综合得分"] = score
        ranked.loc[indices, "验证排名"] = score.rank(method="min", ascending=False)
    ranked["验证排名"] = ranked["验证排名"].astype(int)
    return ranked


def make_plot(results: pd.DataFrame, output_path: Path) -> None:
    configure_chinese_font()
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.5), constrained_layout=True)
    for axis, k in zip(axes, [2, 3]):
        subset = results[results["K"].eq(k)].sort_values("验证排名")
        colors = ["#2F7D75" if name.startswith("自适应") else "#8AA7A4" for name in subset["方法"]]
        bars = axis.barh(subset["方法"], subset["验证综合得分"], color=colors)
        axis.bar_label(bars, fmt="%.3f", padding=3, fontsize=9)
        axis.invert_yaxis()
        axis.set_title(f"K={k} 候选方法验证", fontsize=13, fontweight="bold")
        axis.set_xlabel("验证综合得分")
        axis.grid(axis="x", alpha=0.2)
    fig.savefig(output_path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    data = pd.read_csv(args.input, dtype={"用户ID": str}, encoding="utf-8-sig", low_memory=False).fillna("")
    _, matrices = prepare_features(data)
    views = [matrices[name] for name in VIEW_NAMES]
    equal_matrix = equal_view_matrix(matrices, VIEW_NAMES)

    rows = []
    assignments = data[["用户ID", "数据昵称", "账号类型", "样本层级"]].copy()
    for k in [2, 3]:
        for method in ["等权KMeans", "互动单视图KMeans"]:
            labels, model_matrix, weights = baseline_labels(method, views, equal_matrix, k, RANDOM_STATE)
            stability_mean, stability_std = baseline_stability(
                method,
                views,
                k,
                args.stability_runs,
                args.subsample_ratio,
            )
            row = {"方法": method, "K": k, "gamma": np.nan, "迭代次数": np.nan, "目标函数": np.nan}
            row.update(label_metrics(labels, model_matrix, equal_matrix, views))
            row.update({
                "属性权重": float(weights[0]),
                "内容权重": float(weights[1]),
                "互动权重": float(weights[2]),
                "子采样稳定性ARI均值": stability_mean,
                "子采样稳定性ARI标准差": stability_std,
            })
            rows.append(row)

        for gamma in [1.5, 2.0, 3.0]:
            labels, weights, objective, iterations = fit_adaptive_multiview(
                views,
                k,
                gamma,
                RANDOM_STATE,
                args.n_init,
                args.max_iter,
            )
            model_matrix = weighted_embedding(views, weights, gamma)
            stability_mean, stability_std = adaptive_subsample_stability(
                views,
                k,
                gamma,
                args.stability_runs,
                args.subsample_ratio,
                args.n_init,
                args.max_iter,
            )
            method = f"自适应多视图KMeans(γ={gamma:g})"
            row = {"方法": method, "K": k, "gamma": gamma, "迭代次数": iterations, "目标函数": objective}
            row.update(label_metrics(labels, model_matrix, equal_matrix, views))
            row.update({
                "属性权重": float(weights[0]),
                "内容权重": float(weights[1]),
                "互动权重": float(weights[2]),
                "子采样稳定性ARI均值": stability_mean,
                "子采样稳定性ARI标准差": stability_std,
            })
            rows.append(row)
            assignments[f"K{k}_gamma{gamma:g}_聚类"] = labels + 1

    results = add_validation_rank(pd.DataFrame(rows))
    results = results.sort_values(["K", "验证排名", "方法"]).reset_index(drop=True)
    results.to_csv(args.output_dir / "adaptive_method_comparison.csv", index=False, encoding="utf-8-sig")
    assignments.to_csv(args.output_dir / "adaptive_cluster_assignments.csv", index=False, encoding="utf-8-sig")
    make_plot(results, args.output_dir / "adaptive_method_comparison.png")

    best = {
        str(k): results[results["K"].eq(k)].sort_values("验证排名").iloc[0]["方法"]
        for k in [2, 3]
    }
    summary = {
        "用户数": int(len(data)),
        "候选方法": "自适应加权多视图KMeans",
        "权重更新": "各视图权重与标准化后的簇内离散度成反比，权重和为1",
        "防止指标自循环": "排名使用等权共同空间轮廓系数、平均单视图轮廓系数、子采样稳定性和簇平衡，不使用自适应模型空间轮廓系数单独决定",
        "各K验证最佳": best,
        "说明": "这是候选改进方法验证，不等同于已经形成论文创新；需结合结果决定是否继续。",
    }
    (args.output_dir / "adaptive_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
