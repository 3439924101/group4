from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, silhouette_score


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.run_baseline_clustering import equal_view_matrix, prepare_features


RANDOM_STATE = 20260829
VIEW_NAMES = ["用户属性", "内容兴趣", "互动行为"]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="应用型论文证据统计")
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--edges", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--permutations", type=int, default=5000)
    return parser.parse_args()


def weighted_matrix(views: list[np.ndarray], weights: np.ndarray) -> np.ndarray:
    return np.concatenate(
        [
            view * math.sqrt(float(weight) / view.shape[1])
            for view, weight in zip(views, weights)
        ],
        axis=1,
    )


def edge_arrays(
    user_ids: pd.Series,
    edges: pd.DataFrame,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    index_by_user = {user_id: index for index, user_id in enumerate(user_ids.astype(str))}
    source = edges["源用户ID"].astype(str).map(index_by_user)
    target = edges["目标用户ID"].astype(str).map(index_by_user)
    mask = source.notna() & target.notna() & edges["源用户ID"].astype(str).ne(edges["目标用户ID"].astype(str))
    source_indices = source[mask].astype(int).to_numpy()
    target_indices = target[mask].astype(int).to_numpy()
    weights = pd.to_numeric(edges.loc[mask, "加权互动强度"], errors="coerce").fillna(1.0).clip(lower=0).to_numpy()
    return source_indices, target_indices, weights


def permutation_homophily(
    labels: np.ndarray,
    source: np.ndarray,
    target: np.ndarray,
    edge_weights: np.ndarray,
    permutations: int,
) -> dict[str, float | int]:
    same = labels[source] == labels[target]
    observed = float(same.mean())
    observed_weighted = float(np.average(same.astype(float), weights=edge_weights))
    rng = np.random.default_rng(RANDOM_STATE)
    null = np.empty(permutations, dtype=float)
    null_weighted = np.empty(permutations, dtype=float)
    for index in range(permutations):
        permuted = rng.permutation(labels)
        permuted_same = permuted[source] == permuted[target]
        null[index] = permuted_same.mean()
        null_weighted[index] = np.average(permuted_same.astype(float), weights=edge_weights)
    return {
        "edge_count": int(len(source)),
        "homophily": observed,
        "homophily_null_mean": float(null.mean()),
        "homophily_lift": observed - float(null.mean()),
        "homophily_z": float((observed - null.mean()) / max(null.std(ddof=0), 1e-12)),
        "homophily_p": float((1 + np.sum(null >= observed)) / (permutations + 1)),
        "weighted_homophily": observed_weighted,
        "weighted_homophily_null_mean": float(null_weighted.mean()),
        "weighted_homophily_lift": observed_weighted - float(null_weighted.mean()),
        "weighted_homophily_z": float(
            (observed_weighted - null_weighted.mean()) / max(null_weighted.std(ddof=0), 1e-12)
        ),
        "weighted_homophily_p": float(
            (1 + np.sum(null_weighted >= observed_weighted)) / (permutations + 1)
        ),
    }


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
    source, target, edge_weights = edge_arrays(data["用户ID"], edges)

    agreement_rows = []
    evidence = {}
    labels_by_k = {}
    for k in [2, 3]:
        view_labels = {
            name: KMeans(k, n_init=50, random_state=RANDOM_STATE).fit_predict(matrix)
            for name, matrix in zip(VIEW_NAMES, views)
        }
        for left_index, left_name in enumerate(VIEW_NAMES):
            for right_name in VIEW_NAMES[left_index + 1 :]:
                agreement_rows.append(
                    {
                        "k": k,
                        "left_view": left_name,
                        "right_view": right_name,
                        "ari": float(adjusted_rand_score(view_labels[left_name], view_labels[right_name])),
                    }
                )

        equal_labels = KMeans(k, n_init=100, random_state=RANDOM_STATE).fit_predict(equal_matrix)
        interaction_labels = view_labels["互动行为"]
        labels_by_k[k] = {"equal_fusion": equal_labels, "interaction_view": interaction_labels}
        evidence[str(k)] = {}
        for method, labels in labels_by_k[k].items():
            sizes = np.bincount(labels, minlength=k)
            method_evidence = {
                "cluster_sizes": sorted(sizes.tolist(), reverse=True),
                "equal_space_silhouette": float(silhouette_score(equal_matrix, labels)),
                "average_view_silhouette": float(
                    np.mean([silhouette_score(view, labels) for view in views])
                ),
            }
            method_evidence.update(
                permutation_homophily(labels, source, target, edge_weights, args.permutations)
            )
            evidence[str(k)][method] = method_evidence

    pairwise = pd.DataFrame(agreement_rows)
    pairwise.to_csv(args.output_dir / "pairwise_view_agreement.csv", index=False, encoding="utf-8-sig")

    non_isolated = int(pd.to_numeric(data["核心图孤立标记"], errors="coerce").fillna(1).eq(0).sum())
    summary = {
        "users": int(len(data)),
        "core_directed_edges": int(len(source)),
        "directed_graph_density": float(len(source) / (len(data) * (len(data) - 1))),
        "non_isolated_users": non_isolated,
        "isolated_users": int(len(data) - non_isolated),
        "isolated_user_share": float((len(data) - non_isolated) / len(data)),
        "pairwise_view_agreement_mean": {
            str(k): float(pairwise[pairwise["k"].eq(k)]["ari"].mean())
            for k in [2, 3]
        },
        "cluster_evidence": evidence,
        "permutations": args.permutations,
    }
    (args.output_dir / "application_evidence.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
