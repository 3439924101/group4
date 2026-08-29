from __future__ import annotations

import argparse
import json
import math
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import AgglomerativeClustering, KMeans
from sklearn.metrics import (
    adjusted_rand_score,
    calinski_harabasz_score,
    davies_bouldin_score,
    silhouette_score,
)

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.run_baseline_clustering import equal_view_matrix, prepare_features


RANDOM_STATE = 20260829
VIEW_NAMES = ["用户属性", "内容兴趣", "互动行为"]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="论文可行性首轮多视图聚类实验")
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--edges", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--stability-runs", type=int, default=5)
    parser.add_argument("--subsample-ratio", type=float, default=0.8)
    return parser.parse_args()


def kmeans_labels(matrix: np.ndarray, k: int, seed: int) -> np.ndarray:
    return KMeans(n_clusters=k, n_init=50, random_state=seed).fit_predict(matrix)


def min_cluster_share(labels: np.ndarray, k: int) -> float:
    return float(np.bincount(labels, minlength=k).min() / len(labels))


def subsample_stability_matrix(
    matrix: np.ndarray,
    k: int,
    runs: int,
    ratio: float,
) -> tuple[float, float]:
    fitted: list[tuple[np.ndarray, np.ndarray]] = []
    sample_size = int(round(len(matrix) * ratio))
    for offset in range(runs):
        seed = RANDOM_STATE + 1000 * k + offset
        rng = np.random.default_rng(seed)
        indices = np.sort(rng.choice(len(matrix), size=sample_size, replace=False))
        labels = kmeans_labels(matrix[indices], k, seed)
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


def view_diagnostics(
    views: list[np.ndarray],
    k: int,
    runs: int,
    ratio: float,
) -> tuple[pd.DataFrame, np.ndarray]:
    rows = []
    raw_scores = []
    for name, view in zip(VIEW_NAMES, views):
        labels = kmeans_labels(view, k, RANDOM_STATE)
        silhouette = float(silhouette_score(view, labels))
        stability, stability_std = subsample_stability_matrix(view, k, runs, ratio)
        share = min_cluster_share(labels, k)
        balance = min(share / (1.0 / k), 1.0)
        reliability = (
            max(silhouette, 1e-4) ** 0.50
            * max(stability, 1e-4) ** 0.35
            * max(balance, 1e-4) ** 0.15
        )
        raw_scores.append(reliability)
        rows.append(
            {
                "view": name,
                "k": k,
                "silhouette": silhouette,
                "subsample_stability_ari": stability,
                "subsample_stability_std": stability_std,
                "min_cluster_share": share,
                "balance_score": balance,
                "raw_reliability": reliability,
            }
        )
    weights = np.asarray(raw_scores, dtype=float)
    weights /= weights.sum()
    for row, weight in zip(rows, weights):
        row["normalized_weight"] = float(weight)
    return pd.DataFrame(rows), weights


def weighted_view_matrix(views: list[np.ndarray], weights: np.ndarray) -> np.ndarray:
    blocks = [
        view * math.sqrt(float(weight) / view.shape[1])
        for view, weight in zip(views, weights)
    ]
    return np.concatenate(blocks, axis=1)


def weighted_partition_ensemble(
    views: list[np.ndarray],
    weights: np.ndarray,
    k: int,
    seed: int,
) -> np.ndarray:
    affinity = np.zeros((len(views[0]), len(views[0])), dtype=np.float32)
    for view, weight in zip(views, weights):
        labels = kmeans_labels(view, k, seed)
        affinity += float(weight) * (labels[:, None] == labels[None, :])
    distance = np.clip(1.0 - affinity, 0.0, 1.0)
    np.fill_diagonal(distance, 0.0)
    return AgglomerativeClustering(
        n_clusters=k,
        metric="precomputed",
        linkage="average",
    ).fit_predict(distance)


def confidence_guided_selective_fusion(
    views: list[np.ndarray],
    weights: np.ndarray,
    k: int,
    seed: int,
    anchor_fraction: float,
    complement_strength: float,
) -> tuple[np.ndarray, int]:
    guide_index = int(np.argmax(weights))
    guide = views[guide_index]
    guide_model = KMeans(n_clusters=k, n_init=50, random_state=seed).fit(guide)
    labels = guide_model.labels_.copy()
    distances = guide_model.transform(guide) ** 2
    ordered = np.sort(distances, axis=1)
    confidence = (ordered[:, 1] - ordered[:, 0]) / (ordered[:, 1] + 1e-12)

    anchor_mask = np.zeros(len(labels), dtype=bool)
    for cluster in range(k):
        indices = np.flatnonzero(labels == cluster)
        keep = max(1, int(round(len(indices) * anchor_fraction)))
        chosen = indices[np.argsort(confidence[indices])[-keep:]]
        anchor_mask[chosen] = True
    anchor_labels = labels.copy()

    fusion_weights = weights.copy()
    for index in range(len(fusion_weights)):
        if index != guide_index:
            fusion_weights[index] *= complement_strength
    fusion_weights /= fusion_weights.sum()

    for _ in range(8):
        combined = np.zeros((len(labels), k), dtype=float)
        for view, weight in zip(views, fusion_weights):
            centers = np.vstack([
                view[labels == cluster].mean(axis=0)
                for cluster in range(k)
            ])
            view_distances = np.mean(
                (view[:, None, :] - centers[None, :, :]) ** 2,
                axis=2,
            )
            scale = np.median(np.min(view_distances, axis=1))
            combined += float(weight) * view_distances / max(float(scale), 1e-8)
        new_labels = combined.argmin(axis=1)
        new_labels[anchor_mask] = anchor_labels[anchor_mask]
        if np.array_equal(new_labels, labels):
            break
        labels = new_labels
    return labels, guide_index


def fit_candidate(
    method: str,
    views: list[np.ndarray],
    weights: np.ndarray,
    k: int,
    seed: int,
) -> tuple[np.ndarray, dict[str, float | int | str]]:
    if method == "equal_early_fusion":
        matrix = weighted_view_matrix(views, np.full(3, 1 / 3))
        return kmeans_labels(matrix, k, seed), {}
    if method.startswith("single_"):
        view_index = int(method.rsplit("_", 1)[1])
        return kmeans_labels(views[view_index], k, seed), {"guide_view": VIEW_NAMES[view_index]}
    if method == "reliability_early_fusion":
        matrix = weighted_view_matrix(views, weights)
        return kmeans_labels(matrix, k, seed), {}
    if method == "reliability_partition_ensemble":
        return weighted_partition_ensemble(views, weights, k, seed), {}
    if method.startswith("cgsf_"):
        _, anchor, strength = method.split("_")
        labels, guide_index = confidence_guided_selective_fusion(
            views,
            weights,
            k,
            seed,
            anchor_fraction=float(anchor),
            complement_strength=float(strength),
        )
        return labels, {"guide_view": VIEW_NAMES[guide_index]}
    raise ValueError(f"Unknown method: {method}")


def candidate_subsample_stability(
    method: str,
    views: list[np.ndarray],
    weights: np.ndarray,
    k: int,
    runs: int,
    ratio: float,
) -> tuple[float, float]:
    fitted: list[tuple[np.ndarray, np.ndarray]] = []
    sample_size = int(round(len(views[0]) * ratio))
    for offset in range(runs):
        seed = RANDOM_STATE + 1000 * k + offset
        rng = np.random.default_rng(seed)
        indices = np.sort(rng.choice(len(views[0]), size=sample_size, replace=False))
        subset_views = [view[indices] for view in views]
        labels, _ = fit_candidate(method, subset_views, weights, k, seed)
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


def network_homophily(
    labels: np.ndarray,
    user_ids: pd.Series,
    edges: pd.DataFrame,
) -> dict[str, float | int]:
    label_by_user = dict(zip(user_ids.astype(str), labels.astype(int)))
    working = edges.copy()
    working["source_label"] = working["源用户ID"].astype(str).map(label_by_user)
    working["target_label"] = working["目标用户ID"].astype(str).map(label_by_user)
    working = working.dropna(subset=["source_label", "target_label"])
    working = working[working["源用户ID"].astype(str) != working["目标用户ID"].astype(str)]
    same = working["source_label"].eq(working["target_label"])
    weights = pd.to_numeric(working["加权互动强度"], errors="coerce").fillna(1.0).clip(lower=0)
    observed = float(same.mean()) if len(working) else 0.0
    weighted = float(np.average(same.astype(float), weights=weights)) if weights.sum() else observed
    counts = np.bincount(labels)
    n = len(labels)
    expected = float(np.sum(counts * (counts - 1)) / (n * (n - 1)))
    return {
        "core_edge_count": int(len(working)),
        "edge_homophily": observed,
        "weighted_edge_homophily": weighted,
        "random_expected_homophily": expected,
        "homophily_lift": observed - expected,
        "weighted_homophily_lift": weighted - expected,
    }


def evaluate_labels(
    method: str,
    labels: np.ndarray,
    views: list[np.ndarray],
    equal_matrix: np.ndarray,
    user_ids: pd.Series,
    edges: pd.DataFrame,
    k: int,
) -> dict[str, float | int | str]:
    view_silhouettes = [float(silhouette_score(view, labels)) for view in views]
    sizes = np.bincount(labels, minlength=k)
    metrics: dict[str, float | int | str] = {
        "method": method,
        "k": k,
        "equal_space_silhouette": float(silhouette_score(equal_matrix, labels)),
        "average_view_silhouette": float(np.mean(view_silhouettes)),
        "attribute_silhouette": view_silhouettes[0],
        "content_silhouette": view_silhouettes[1],
        "interaction_silhouette": view_silhouettes[2],
        "equal_space_ch": float(calinski_harabasz_score(equal_matrix, labels)),
        "equal_space_dbi": float(davies_bouldin_score(equal_matrix, labels)),
        "min_cluster_size": int(sizes.min()),
        "min_cluster_share": float(sizes.min() / len(labels)),
        "cluster_sizes": "|".join(map(str, sorted(sizes.tolist(), reverse=True))),
    }
    metrics.update(network_homophily(labels, user_ids, edges))
    return metrics


def add_rank(results: pd.DataFrame) -> pd.DataFrame:
    ranked = results.copy()
    ranked["validation_score"] = np.nan
    ranked["validation_rank"] = np.nan
    for _, indices in ranked.groupby("k").groups.items():
        subset = ranked.loc[indices]
        components = []
        for column in [
            "equal_space_silhouette",
            "average_view_silhouette",
            "subsample_stability_ari",
            "min_cluster_share",
            "weighted_homophily_lift",
        ]:
            values = subset[column].astype(float)
            span = values.max() - values.min()
            normalized = (
                (values - values.min()) / span
                if span > 0
                else pd.Series(1.0, index=values.index)
            )
            components.append(normalized)
        score = (
            0.25 * components[0]
            + 0.25 * components[1]
            + 0.25 * components[2]
            + 0.10 * components[3]
            + 0.15 * components[4]
        )
        ranked.loc[indices, "validation_score"] = score
        ranked.loc[indices, "validation_rank"] = score.rank(method="min", ascending=False)
    ranked["validation_rank"] = ranked["validation_rank"].astype(int)
    return ranked.sort_values(["k", "validation_rank", "method"])


def main() -> None:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    data = pd.read_csv(args.input, dtype={"用户ID": str}, encoding="utf-8-sig", low_memory=False).fillna("")
    edges = pd.read_csv(
        args.edges,
        dtype={"源用户ID": str, "目标用户ID": str},
        encoding="utf-8-sig",
        low_memory=False,
    )
    _, matrices = prepare_features(data)
    views = [matrices[name] for name in VIEW_NAMES]
    equal_matrix = equal_view_matrix(matrices, VIEW_NAMES)

    methods = [
        "equal_early_fusion",
        "single_0",
        "single_1",
        "single_2",
        "reliability_early_fusion",
        "reliability_partition_ensemble",
        "cgsf_0.50_0.25",
        "cgsf_0.50_0.50",
        "cgsf_0.50_1.00",
        "cgsf_0.70_0.25",
        "cgsf_0.70_0.50",
        "cgsf_0.70_1.00",
    ]

    diagnostics = []
    results = []
    assignments = data[["用户ID", "数据昵称", "账号类型", "地域类型"]].copy()
    labels_by_method: dict[tuple[int, str], np.ndarray] = {}

    for k in [2, 3]:
        view_frame, weights = view_diagnostics(
            views,
            k,
            args.stability_runs,
            args.subsample_ratio,
        )
        diagnostics.append(view_frame)
        for method in methods:
            labels, metadata = fit_candidate(method, views, weights, k, RANDOM_STATE)
            row = evaluate_labels(method, labels, views, equal_matrix, data["用户ID"], edges, k)
            stability, stability_std = candidate_subsample_stability(
                method,
                views,
                weights,
                k,
                args.stability_runs,
                args.subsample_ratio,
            )
            row["subsample_stability_ari"] = stability
            row["subsample_stability_std"] = stability_std
            row.update(metadata)
            results.append(row)
            labels_by_method[(k, method)] = labels

    result_frame = add_rank(pd.DataFrame(results))
    diagnostics_frame = pd.concat(diagnostics, ignore_index=True)
    result_frame.to_csv(args.output_dir / "method_comparison.csv", index=False, encoding="utf-8-sig")
    diagnostics_frame.to_csv(args.output_dir / "view_diagnostics.csv", index=False, encoding="utf-8-sig")

    best_methods = {}
    for k in [2, 3]:
        best = result_frame[result_frame["k"].eq(k)].iloc[0]
        method = str(best["method"])
        best_methods[str(k)] = method
        assignments[f"k{k}_{method}"] = labels_by_method[(k, method)] + 1
    assignments.to_csv(args.output_dir / "best_assignments.csv", index=False, encoding="utf-8-sig")

    summary = {
        "sample_count": int(len(data)),
        "core_edge_count": int(len(edges)),
        "candidate_methods": methods,
        "best_method_by_k": best_methods,
        "ranking_note": "综合分仅用于首轮可行性筛选，正式论文需补充公开数据集与参数敏感性实验。",
        "training_uses_core_network": False,
        "core_network_role": "仅作为外部同群性验证，不参与聚类训练或方法选择变量构造。",
    }
    (args.output_dir / "feasibility_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
