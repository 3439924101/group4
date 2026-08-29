from __future__ import annotations

import argparse
import json
import math
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score, silhouette_score
from sklearn.preprocessing import StandardScaler


RANDOM_STATE = 20260829
VIEW_FILES = {
    "fou": "mfeat-fou",
    "fac": "mfeat-fac",
    "kar": "mfeat-kar",
    "pix": "mfeat-pix",
    "zer": "mfeat-zer",
    "mor": "mfeat-mor",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="UCI Multiple Features 噪声视图压力测试")
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--runs", type=int, default=5)
    return parser.parse_args()


def load_views(data_dir: Path) -> tuple[list[str], list[np.ndarray], np.ndarray]:
    names = list(VIEW_FILES)
    views = []
    for name in names:
        matrix = np.loadtxt(data_dir / VIEW_FILES[name])
        views.append(StandardScaler().fit_transform(matrix))
    labels = np.repeat(np.arange(10), 200)
    return names, views, labels


def weighted_matrix(views: list[np.ndarray], weights: np.ndarray) -> np.ndarray:
    return np.concatenate(
        [
            view * math.sqrt(float(weight) / view.shape[1])
            for view, weight in zip(views, weights)
        ],
        axis=1,
    )


def minmax(values: np.ndarray) -> np.ndarray:
    values = np.asarray(values, dtype=float)
    span = values.max() - values.min()
    if span <= 1e-12:
        return np.ones_like(values)
    return (values - values.min()) / span


def subsample_stability(view: np.ndarray, k: int, seed: int) -> float:
    fitted = []
    sample_size = int(round(len(view) * 0.8))
    for offset in range(3):
        rng = np.random.default_rng(seed + offset)
        indices = np.sort(rng.choice(len(view), size=sample_size, replace=False))
        labels = KMeans(k, n_init=10, random_state=seed + offset).fit_predict(view[indices])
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
    return float(np.mean(scores))


def estimate_weights(
    views: list[np.ndarray],
    k: int,
    seed: int,
) -> tuple[pd.DataFrame, dict[str, np.ndarray]]:
    partitions = [
        KMeans(k, n_init=20, random_state=seed).fit_predict(view)
        for view in views
    ]
    silhouettes = np.array([
        silhouette_score(view, labels)
        for view, labels in zip(views, partitions)
    ])
    stabilities = np.array([
        subsample_stability(view, k, seed + 100 * index)
        for index, view in enumerate(views)
    ])
    agreements = np.array([
        np.mean([
            adjusted_rand_score(partitions[left], partitions[right])
            for right in range(len(views))
            if right != left
        ])
        for left in range(len(views))
    ])

    clusterability_raw = np.sqrt(np.maximum(silhouettes, 1e-6)) * np.maximum(stabilities, 1e-6) ** 0.35
    clusterability_weights = clusterability_raw / clusterability_raw.sum()

    quality = 0.25 * minmax(silhouettes) + 0.20 * minmax(stabilities) + 0.55 * minmax(agreements)
    logits = 3.0 * (quality - quality.max())
    agreement_weights = np.exp(logits)
    agreement_weights /= agreement_weights.sum()

    top_count = max(2, math.ceil(len(views) / 2))
    top_indices = np.argsort(quality)[-top_count:]
    top_weights = np.zeros(len(views), dtype=float)
    top_weights[top_indices] = 1.0 / top_count

    diagnostics = pd.DataFrame(
        {
            "silhouette": silhouettes,
            "subsample_stability_ari": stabilities,
            "cross_view_agreement_ari": agreements,
            "agreement_quality": quality,
            "clusterability_weight": clusterability_weights,
            "agreement_weight": agreement_weights,
            "top_half_weight": top_weights,
        }
    )
    return diagnostics, {
        "equal": np.full(len(views), 1.0 / len(views)),
        "clusterability_weighted": clusterability_weights,
        "agreement_weighted": agreement_weights,
        "agreement_top_half": top_weights,
    }


def add_noise(
    views: list[np.ndarray],
    noise_std: float,
    seed: int,
) -> list[np.ndarray]:
    rng = np.random.default_rng(seed)
    result = [view.copy() for view in views]
    for index in [1, 3]:
        noise = rng.normal(0.0, 1.0, size=result[index].shape)
        result[index] = (result[index] + noise_std * noise) / math.sqrt(1.0 + noise_std**2)
    return result


def clustering_accuracy(true_labels: np.ndarray, predicted: np.ndarray) -> float:
    classes = int(max(true_labels.max(), predicted.max()) + 1)
    matrix = np.zeros((classes, classes), dtype=np.int64)
    for truth, cluster in zip(true_labels, predicted):
        matrix[int(cluster), int(truth)] += 1
    rows, columns = linear_sum_assignment(matrix.max() - matrix)
    return float(matrix[rows, columns].sum() / len(true_labels))


def evaluate(true_labels: np.ndarray, predicted: np.ndarray) -> dict[str, float]:
    return {
        "acc": clustering_accuracy(true_labels, predicted),
        "nmi": float(normalized_mutual_info_score(true_labels, predicted)),
        "ari": float(adjusted_rand_score(true_labels, predicted)),
    }


def main() -> None:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    names, clean_views, true_labels = load_views(args.data_dir)

    result_rows = []
    diagnostic_rows = []
    noise_levels = [0.0, 0.5, 1.0, 2.0, 4.0]
    for run in range(args.runs):
        seed = RANDOM_STATE + run
        for noise_std in noise_levels:
            views = add_noise(clean_views, noise_std, seed)
            diagnostics, method_weights = estimate_weights(views, 10, seed)
            diagnostics.insert(0, "view", names)
            diagnostics.insert(1, "run", run)
            diagnostics.insert(2, "noise_std", noise_std)
            diagnostic_rows.append(diagnostics)

            for method, weights in method_weights.items():
                matrix = weighted_matrix(views, weights)
                predicted = KMeans(10, n_init=30, random_state=seed).fit_predict(matrix)
                row = {"run": run, "noise_std": noise_std, "method": method}
                row.update(evaluate(true_labels, predicted))
                result_rows.append(row)

            selected_index = int(diagnostics["agreement_quality"].to_numpy().argmax())
            predicted = KMeans(10, n_init=30, random_state=seed).fit_predict(views[selected_index])
            row = {
                "run": run,
                "noise_std": noise_std,
                "method": "agreement_best_single",
                "selected_view": names[selected_index],
            }
            row.update(evaluate(true_labels, predicted))
            result_rows.append(row)

    raw_results = pd.DataFrame(result_rows)
    diagnostics = pd.concat(diagnostic_rows, ignore_index=True)
    summary = (
        raw_results.groupby(["noise_std", "method"], as_index=False)
        .agg(
            acc_mean=("acc", "mean"),
            acc_std=("acc", "std"),
            nmi_mean=("nmi", "mean"),
            nmi_std=("nmi", "std"),
            ari_mean=("ari", "mean"),
            ari_std=("ari", "std"),
        )
        .sort_values(["noise_std", "ari_mean"], ascending=[True, False])
    )

    raw_results.to_csv(args.output_dir / "benchmark_runs.csv", index=False, encoding="utf-8-sig")
    summary.to_csv(args.output_dir / "benchmark_summary.csv", index=False, encoding="utf-8-sig")
    diagnostics.to_csv(args.output_dir / "view_weight_diagnostics.csv", index=False, encoding="utf-8-sig")

    best_by_noise = {
        str(noise): str(group.iloc[0]["method"])
        for noise, group in summary.groupby("noise_std", sort=True)
    }
    metadata = {
        "dataset": "UCI Multiple Features",
        "dataset_doi": "10.24432/C5HC70",
        "instances": 2000,
        "classes": 10,
        "views": names,
        "corrupted_views": ["fac", "pix"],
        "noise_levels": noise_levels,
        "runs": args.runs,
        "best_method_by_noise_ari": best_by_noise,
    }
    (args.output_dir / "benchmark_metadata.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(metadata, ensure_ascii=False))


if __name__ == "__main__":
    main()
