from __future__ import annotations

import argparse
import json
import random
import time
from itertools import combinations
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import torch.nn.functional as F
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, calinski_harabasz_score, davies_bouldin_score, silhouette_score

from run_baseline_clustering import RANDOM_STATE, configure_chinese_font, equal_view_matrix, prepare_features


VIEW_NAMES = ["用户属性", "内容兴趣", "互动行为"]
VARIANTS = ["IDEC基线", "IDEC+B自适应输入", "IDEC+A多视图对比", "IDEC+A+B完整模型"]


def parse_args() -> argparse.Namespace:
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description="IDEC与多视图自适应深度聚类消融实验")
    parser.add_argument(
        "--input",
        type=Path,
        default=root / "outputs" / "modeling_tables_v2" / "user_features.csv",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=root / "outputs" / "deep_clustering",
    )
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--pretrain-epochs", type=int, default=120)
    parser.add_argument("--cluster-epochs", type=int, default=100)
    parser.add_argument("--latent-dim", type=int, default=10)
    parser.add_argument("--learning-rate", type=float, default=1e-3)
    parser.add_argument("--cluster-weight", type=float, default=0.1)
    parser.add_argument("--contrastive-weight", type=float, default=0.02)
    parser.add_argument("--contrastive-temperature", type=float, default=0.2)
    parser.add_argument("--contrastive-batch-size", type=int, default=512)
    parser.add_argument("--entropy-weight", type=float, default=0.001)
    parser.add_argument("--device", choices=["auto", "cuda", "cpu"], default="auto")
    return parser.parse_args()


def seed_everything(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False


def resolve_device(requested: str) -> torch.device:
    if requested == "cpu":
        return torch.device("cpu")
    if requested == "cuda":
        if not torch.cuda.is_available():
            raise RuntimeError("CUDA was requested but is unavailable")
        return torch.device("cuda")
    return torch.device("cuda" if torch.cuda.is_available() else "cpu")


def mlp(dims: list[int], final_activation: bool) -> nn.Sequential:
    layers: list[nn.Module] = []
    for index in range(len(dims) - 1):
        layers.append(nn.Linear(dims[index], dims[index + 1]))
        if index < len(dims) - 2 or final_activation:
            layers.append(nn.ReLU())
    return nn.Sequential(*layers)


class DeepClusterModel(nn.Module):
    def __init__(self, k: int, latent_dim: int) -> None:
        super().__init__()
        self.k = k
        self.latent_dim = latent_dim
        self.cluster_centers = nn.Parameter(torch.empty(k, latent_dim))
        nn.init.xavier_uniform_(self.cluster_centers)

    def encode_and_losses(self, views: list[torch.Tensor]) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        raise NotImplementedError

    def view_weights(self) -> torch.Tensor:
        return torch.full((3,), 1 / 3, device=self.cluster_centers.device)

    def soft_assign(self, latent: torch.Tensor) -> torch.Tensor:
        distances = torch.sum((latent[:, None, :] - self.cluster_centers[None, :, :]) ** 2, dim=2)
        q = 1.0 / (1.0 + distances)
        return q / torch.sum(q, dim=1, keepdim=True)


class IDECModel(DeepClusterModel):
    def __init__(
        self,
        input_dims: list[int],
        k: int,
        latent_dim: int,
        adaptive_input: bool,
        entropy_weight: float,
    ) -> None:
        super().__init__(k, latent_dim)
        self.input_dims = input_dims
        self.adaptive_input = adaptive_input
        self.entropy_weight = entropy_weight
        total_dim = sum(input_dims)
        self.encoder = mlp([total_dim, 64, 32, latent_dim], final_activation=False)
        self.decoder = mlp([latent_dim, 32, 64, total_dim], final_activation=False)
        self.view_logits = nn.Parameter(torch.zeros(len(input_dims)), requires_grad=adaptive_input)

    def view_weights(self) -> torch.Tensor:
        return torch.softmax(self.view_logits, dim=0) if self.adaptive_input else super().view_weights()

    def encode_and_losses(self, views: list[torch.Tensor]) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        blocks = [view / np.sqrt(view.shape[1]) for view in views]
        target = torch.cat(blocks, dim=1)
        weights = self.view_weights()
        if self.adaptive_input:
            scaled = [block * torch.sqrt(weights[index] * len(views)) for index, block in enumerate(blocks)]
            encoded_input = torch.cat(scaled, dim=1)
        else:
            encoded_input = target
        latent = self.encoder(encoded_input)
        reconstruction = self.decoder(latent)
        reconstruction_loss = F.mse_loss(reconstruction, target)
        entropy = torch.sum(weights * torch.log(weights.clamp_min(1e-8))) if self.adaptive_input else target.new_tensor(0.0)
        return latent, reconstruction_loss, self.entropy_weight * entropy


class MultiViewIDECModel(DeepClusterModel):
    def __init__(
        self,
        input_dims: list[int],
        k: int,
        latent_dim: int,
        adaptive_weights: bool,
        contrastive_weight: float,
        contrastive_temperature: float,
        contrastive_batch_size: int,
        entropy_weight: float,
    ) -> None:
        super().__init__(k, latent_dim)
        self.adaptive_weights = adaptive_weights
        self.contrastive_weight = contrastive_weight
        self.contrastive_temperature = contrastive_temperature
        self.contrastive_batch_size = contrastive_batch_size
        self.entropy_weight = entropy_weight
        self.encoders = nn.ModuleList([
            mlp([input_dim, 32, 16, latent_dim], final_activation=False)
            for input_dim in input_dims
        ])
        self.decoders = nn.ModuleList([
            mlp([latent_dim, 16, 32, input_dim], final_activation=False)
            for input_dim in input_dims
        ])
        self.fusion = mlp([latent_dim * len(input_dims), 20, latent_dim], final_activation=False)
        self.view_logits = nn.Parameter(torch.zeros(len(input_dims)), requires_grad=adaptive_weights)

    def view_weights(self) -> torch.Tensor:
        return torch.softmax(self.view_logits, dim=0) if self.adaptive_weights else super().view_weights()

    def contrastive_loss(self, left: torch.Tensor, right: torch.Tensor) -> torch.Tensor:
        if len(left) > self.contrastive_batch_size:
            indices = torch.randperm(len(left), device=left.device)[: self.contrastive_batch_size]
            left = left[indices]
            right = right[indices]
        left = F.normalize(left, dim=1)
        right = F.normalize(right, dim=1)
        logits = (left @ right.T) / self.contrastive_temperature
        targets = torch.arange(len(left), device=left.device)
        return 0.5 * (F.cross_entropy(logits, targets) + F.cross_entropy(logits.T, targets))

    def encode_and_losses(self, views: list[torch.Tensor]) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        latents = [encoder(view) for encoder, view in zip(self.encoders, views)]
        weights = self.view_weights()
        scaled_latents = [latent * torch.sqrt(weights[index] * len(latents)) for index, latent in enumerate(latents)]
        fused = self.fusion(torch.cat(scaled_latents, dim=1))
        reconstruction_losses = [
            F.mse_loss(decoder(latent), view)
            for decoder, latent, view in zip(self.decoders, latents, views)
        ]
        reconstruction_loss = torch.stack(reconstruction_losses).mean()
        contrastive = torch.stack([
            self.contrastive_loss(latents[left], latents[right])
            for left, right in combinations(range(len(latents)), 2)
        ]).mean()
        regularization = self.contrastive_weight * contrastive
        if self.adaptive_weights:
            entropy = torch.sum(weights * torch.log(weights.clamp_min(1e-8)))
            regularization = regularization + self.entropy_weight * entropy
        return fused, reconstruction_loss, regularization


def make_model(
    variant: str,
    input_dims: list[int],
    k: int,
    args: argparse.Namespace,
) -> DeepClusterModel:
    if variant == "IDEC基线":
        return IDECModel(input_dims, k, args.latent_dim, adaptive_input=False, entropy_weight=args.entropy_weight)
    if variant == "IDEC+B自适应输入":
        return IDECModel(input_dims, k, args.latent_dim, adaptive_input=True, entropy_weight=args.entropy_weight)
    if variant == "IDEC+A多视图对比":
        return MultiViewIDECModel(
            input_dims,
            k,
            args.latent_dim,
            adaptive_weights=False,
            contrastive_weight=args.contrastive_weight,
            contrastive_temperature=args.contrastive_temperature,
            contrastive_batch_size=args.contrastive_batch_size,
            entropy_weight=args.entropy_weight,
        )
    if variant == "IDEC+A+B完整模型":
        return MultiViewIDECModel(
            input_dims,
            k,
            args.latent_dim,
            adaptive_weights=True,
            contrastive_weight=args.contrastive_weight,
            contrastive_temperature=args.contrastive_temperature,
            contrastive_batch_size=args.contrastive_batch_size,
            entropy_weight=args.entropy_weight,
        )
    raise ValueError(variant)


def target_distribution(q: torch.Tensor) -> torch.Tensor:
    weight = (q ** 2) / torch.sum(q, dim=0, keepdim=True).clamp_min(1e-8)
    return weight / torch.sum(weight, dim=1, keepdim=True).clamp_min(1e-8)


def train_model(
    model: DeepClusterModel,
    views: list[torch.Tensor],
    k: int,
    seed: int,
    args: argparse.Namespace,
) -> tuple[np.ndarray, np.ndarray, dict[str, float | int | list[float]]]:
    model.train()
    optimizer = torch.optim.Adam(model.parameters(), lr=args.learning_rate)
    for _ in range(args.pretrain_epochs):
        optimizer.zero_grad(set_to_none=True)
        _, reconstruction_loss, regularization = model.encode_and_losses(views)
        loss = reconstruction_loss + regularization
        loss.backward()
        optimizer.step()

    model.eval()
    with torch.no_grad():
        latent, _, _ = model.encode_and_losses(views)
    initial = KMeans(n_clusters=k, n_init=50, random_state=seed).fit(latent.detach().cpu().numpy())
    model.cluster_centers.data.copy_(torch.as_tensor(initial.cluster_centers_, dtype=torch.float32, device=latent.device))

    optimizer = torch.optim.Adam(model.parameters(), lr=args.learning_rate * 0.5)
    previous_labels: np.ndarray | None = None
    final_losses = {"重构损失": np.nan, "聚类损失": np.nan, "正则损失": np.nan}
    epochs_used = args.cluster_epochs
    for epoch in range(args.cluster_epochs):
        model.train()
        optimizer.zero_grad(set_to_none=True)
        latent, reconstruction_loss, regularization = model.encode_and_losses(views)
        q = model.soft_assign(latent)
        p = target_distribution(q.detach())
        clustering_loss = F.kl_div(torch.log(q.clamp_min(1e-8)), p, reduction="batchmean")
        loss = reconstruction_loss + args.cluster_weight * clustering_loss + regularization
        loss.backward()
        optimizer.step()

        final_losses = {
            "重构损失": float(reconstruction_loss.detach().cpu()),
            "聚类损失": float(clustering_loss.detach().cpu()),
            "正则损失": float(regularization.detach().cpu()),
        }
        if (epoch + 1) % 5 == 0:
            labels = q.argmax(dim=1).detach().cpu().numpy()
            if previous_labels is not None:
                delta = float(np.mean(labels != previous_labels))
                if epoch >= 24 and delta < 0.001:
                    epochs_used = epoch + 1
                    break
            previous_labels = labels

    model.eval()
    with torch.no_grad():
        latent, _, _ = model.encode_and_losses(views)
        labels = model.soft_assign(latent).argmax(dim=1)
        weights = model.view_weights()
    training = {
        "预训练轮数": args.pretrain_epochs,
        "聚类训练轮数": epochs_used,
        "属性权重": float(weights[0].detach().cpu()),
        "内容权重": float(weights[1].detach().cpu()),
        "互动权重": float(weights[2].detach().cpu()),
        **final_losses,
    }
    return labels.cpu().numpy(), latent.cpu().numpy(), training


def safe_metrics(matrix: np.ndarray, labels: np.ndarray, prefix: str) -> dict[str, float]:
    if len(np.unique(labels)) < 2:
        return {
            f"{prefix}轮廓系数": np.nan,
            f"{prefix}CH指数": np.nan,
            f"{prefix}DBI指数": np.nan,
        }
    return {
        f"{prefix}轮廓系数": float(silhouette_score(matrix, labels)),
        f"{prefix}CH指数": float(calinski_harabasz_score(matrix, labels)),
        f"{prefix}DBI指数": float(davies_bouldin_score(matrix, labels)),
    }


def deep_run(
    variant: str,
    arrays: list[np.ndarray],
    equal_matrix: np.ndarray,
    k: int,
    seed: int,
    device: torch.device,
    args: argparse.Namespace,
) -> tuple[dict[str, float | int | str], np.ndarray]:
    seed_everything(seed)
    views = [torch.as_tensor(array, dtype=torch.float32, device=device) for array in arrays]
    model = make_model(variant, [array.shape[1] for array in arrays], k, args).to(device)
    if device.type == "cuda":
        torch.cuda.synchronize()
    started = time.perf_counter()
    labels, latent, training = train_model(model, views, k, seed, args)
    if device.type == "cuda":
        torch.cuda.synchronize()
    elapsed = time.perf_counter() - started
    sizes = np.bincount(labels, minlength=k)
    row: dict[str, float | int | str] = {
        "方法": variant,
        "K": k,
        "随机种子": seed,
        "运行秒数": elapsed,
        "实际簇数": int(len(np.unique(labels))),
        "最小簇规模": int(sizes.min()),
        "最小簇占比": float(sizes.min() / len(labels)),
        "最大簇规模": int(sizes.max()),
    }
    row.update(safe_metrics(latent, labels, "潜空间"))
    row.update(safe_metrics(equal_matrix, labels, "原始等权空间"))
    row.update(training)
    return row, labels


def kmeans_run(equal_matrix: np.ndarray, k: int, seed: int) -> tuple[dict[str, float | int | str], np.ndarray]:
    started = time.perf_counter()
    labels = KMeans(n_clusters=k, n_init=50, random_state=seed).fit_predict(equal_matrix)
    sizes = np.bincount(labels, minlength=k)
    row: dict[str, float | int | str] = {
        "方法": "KMeans等权基线",
        "K": k,
        "随机种子": seed,
        "运行秒数": time.perf_counter() - started,
        "实际簇数": int(len(np.unique(labels))),
        "最小簇规模": int(sizes.min()),
        "最小簇占比": float(sizes.min() / len(labels)),
        "最大簇规模": int(sizes.max()),
        "潜空间轮廓系数": float(silhouette_score(equal_matrix, labels)),
        "潜空间CH指数": float(calinski_harabasz_score(equal_matrix, labels)),
        "潜空间DBI指数": float(davies_bouldin_score(equal_matrix, labels)),
        "原始等权空间轮廓系数": float(silhouette_score(equal_matrix, labels)),
        "原始等权空间CH指数": float(calinski_harabasz_score(equal_matrix, labels)),
        "原始等权空间DBI指数": float(davies_bouldin_score(equal_matrix, labels)),
        "预训练轮数": 0,
        "聚类训练轮数": 0,
        "属性权重": 1 / 3,
        "内容权重": 1 / 3,
        "互动权重": 1 / 3,
        "重构损失": np.nan,
        "聚类损失": np.nan,
        "正则损失": np.nan,
    }
    return row, labels


def summarize_runs(run_data: pd.DataFrame, label_sets: dict[tuple[str, int], list[np.ndarray]]) -> pd.DataFrame:
    metric_columns = [
        "潜空间轮廓系数",
        "潜空间CH指数",
        "潜空间DBI指数",
        "原始等权空间轮廓系数",
        "原始等权空间CH指数",
        "原始等权空间DBI指数",
        "最小簇占比",
        "属性权重",
        "内容权重",
        "互动权重",
        "运行秒数",
    ]
    rows = []
    for (method, k), group in run_data.groupby(["方法", "K"], sort=False):
        row: dict[str, float | int | str] = {"方法": method, "K": int(k), "运行次数": int(len(group))}
        for column in metric_columns:
            row[f"{column}均值"] = float(group[column].mean())
            row[f"{column}标准差"] = float(group[column].std(ddof=0))
        labels = label_sets[(method, int(k))]
        pair_scores = [adjusted_rand_score(labels[left], labels[right]) for left, right in combinations(range(len(labels)), 2)]
        row["随机初始化稳定性ARI均值"] = float(np.mean(pair_scores)) if pair_scores else 1.0
        row["随机初始化稳定性ARI标准差"] = float(np.std(pair_scores, ddof=0)) if pair_scores else 0.0
        row["塌缩运行数"] = int((group["实际簇数"] < int(k)).sum())
        rows.append(row)
    return pd.DataFrame(rows)


def add_rank(summary: pd.DataFrame) -> pd.DataFrame:
    result = summary.copy()
    result["综合得分"] = np.nan
    result["综合排名"] = np.nan
    for _, indices in result.groupby("K").groups.items():
        subset = result.loc[indices]
        components = []
        for column, higher_is_better in [
            ("潜空间轮廓系数均值", True),
            ("原始等权空间轮廓系数均值", True),
            ("随机初始化稳定性ARI均值", True),
            ("最小簇占比均值", True),
        ]:
            values = subset[column].astype(float)
            span = values.max() - values.min()
            normalized = (values - values.min()) / span if span > 0 else pd.Series(1.0, index=values.index)
            components.append(normalized if higher_is_better else 1.0 - normalized)
        score = 0.30 * components[0] + 0.30 * components[1] + 0.30 * components[2] + 0.10 * components[3]
        result.loc[indices, "综合得分"] = score
        result.loc[indices, "综合排名"] = score.rank(method="min", ascending=False)
    result["综合排名"] = result["综合排名"].astype(int)
    return result.sort_values(["K", "综合排名", "方法"]).reset_index(drop=True)


def make_plot(summary: pd.DataFrame, output_path: Path) -> None:
    configure_chinese_font()
    fig, axes = plt.subplots(1, 2, figsize=(14, 5.8), constrained_layout=True)
    for axis, k in zip(axes, [2, 3]):
        subset = summary[summary["K"].eq(k)].sort_values("综合排名")
        colors = ["#2F7D75" if method == "IDEC+A+B完整模型" else "#8AA7A4" for method in subset["方法"]]
        bars = axis.barh(subset["方法"], subset["综合得分"], color=colors)
        axis.bar_label(bars, fmt="%.3f", padding=3, fontsize=9)
        axis.invert_yaxis()
        axis.set_title(f"K={k} 深度聚类消融", fontsize=14, fontweight="bold")
        axis.set_xlabel("综合得分（同一K内比较）")
        axis.grid(axis="x", alpha=0.2)
    fig.savefig(output_path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    device = resolve_device(args.device)
    data = pd.read_csv(args.input, dtype={"用户ID": str}, encoding="utf-8-sig", low_memory=False).fillna("")
    _, matrices = prepare_features(data)
    arrays = [matrices[name].astype(np.float32) for name in VIEW_NAMES]
    equal_matrix = equal_view_matrix(matrices, VIEW_NAMES).astype(np.float32)
    seeds = [RANDOM_STATE + offset for offset in range(args.runs)]

    run_rows = []
    label_sets: dict[tuple[str, int], list[np.ndarray]] = {}
    assignments = data[["用户ID", "数据昵称", "账号类型", "样本层级"]].copy()
    for k in [2, 3]:
        methods = ["KMeans等权基线", *VARIANTS]
        for method in methods:
            label_sets[(method, k)] = []
            for run_index, seed in enumerate(seeds, start=1):
                if method == "KMeans等权基线":
                    row, labels = kmeans_run(equal_matrix, k, seed)
                else:
                    row, labels = deep_run(method, arrays, equal_matrix, k, seed, device, args)
                run_rows.append(row)
                label_sets[(method, k)].append(labels)
                assignments[f"{method}_K{k}_第{run_index}次"] = labels + 1
                print(
                    f"done method={method} k={k} run={run_index}/{args.runs} "
                    f"sil={row['潜空间轮廓系数']:.4f} stable-space={row['原始等权空间轮廓系数']:.4f}",
                    flush=True,
                )

    run_data = pd.DataFrame(run_rows)
    summary = add_rank(summarize_runs(run_data, label_sets))
    run_data.to_csv(args.output_dir / "deep_clustering_runs.csv", index=False, encoding="utf-8-sig")
    summary.to_csv(args.output_dir / "deep_clustering_summary.csv", index=False, encoding="utf-8-sig")
    assignments.to_csv(args.output_dir / "deep_cluster_assignments.csv", index=False, encoding="utf-8-sig")
    make_plot(summary, args.output_dir / "deep_clustering_ablation.png")

    best = {
        str(k): summary[summary["K"].eq(k)].sort_values("综合排名").iloc[0]["方法"]
        for k in [2, 3]
    }
    metadata = {
        "用户数": int(len(data)),
        "设备": str(device),
        "GPU": torch.cuda.get_device_name(0) if device.type == "cuda" else None,
        "PyTorch": torch.__version__,
        "随机种子": seeds,
        "训练参数": {
            "预训练轮数": args.pretrain_epochs,
            "聚类训练轮数上限": args.cluster_epochs,
            "潜空间维度": args.latent_dim,
            "学习率": args.learning_rate,
            "聚类损失权重": args.cluster_weight,
            "对比损失权重": args.contrastive_weight,
            "对比温度": args.contrastive_temperature,
            "对比批大小": args.contrastive_batch_size,
            "熵正则权重": args.entropy_weight,
        },
        "各K综合最佳": best,
        "排名口径": "潜空间轮廓、原始等权空间轮廓、随机初始化稳定性、最小簇占比等权重组合；综合得分仅用于同一K内初筛。",
    }
    (args.output_dir / "deep_experiment_metadata.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(metadata, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
