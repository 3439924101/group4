# 论文可行性实验

本目录属于 `paper-feasibility` 独立分支，用于评估海南民族文旅微博用户聚类课题的论文可行性。实验不修改原项目数据和既有成果。

## 文件说明

- `run_feasibility_experiment.py`：海南微博数据的首轮多视图候选方法比较
- `analyze_application_evidence.py`：视图冲突、网络稀疏性和关系同群置换检验
- `run_uci_noisy_view_benchmark.py`：UCI Multiple Features 噪声视图公开基准
- `PAPER_FEASIBILITY.md`：论文可行性结论和风险说明
- `PAPER_OUTLINE.md`：普通会议应用型论文结构草案
- `outputs/`：本轮实验产生的可复核结果

## 海南微博首轮实验

```powershell
python paper_experiments/run_feasibility_experiment.py `
  --input C:/pycharm/group_4/outputs/modeling_tables_v2/user_features.csv `
  --edges C:/pycharm/group_4/outputs/modeling_tables_v2/core_user_edges.csv `
  --output-dir paper_experiments/outputs/round1
```

## 应用证据统计

```powershell
python paper_experiments/analyze_application_evidence.py `
  --input C:/pycharm/group_4/outputs/modeling_tables_v2/user_features.csv `
  --edges C:/pycharm/group_4/outputs/modeling_tables_v2/core_user_edges.csv `
  --output-dir paper_experiments/outputs/application_evidence `
  --permutations 5000
```

## UCI 公开基准

数据来自 UCI Machine Learning Repository 的 Multiple Features 数据集，DOI 为 `10.24432/C5HC70`，许可为 CC BY 4.0。公开数据保存在本地 `paper_experiments/data/`，不会提交到项目仓库。

```powershell
python paper_experiments/run_uci_noisy_view_benchmark.py `
  --data-dir paper_experiments/data/uci_mfeat/raw `
  --output-dir paper_experiments/outputs/uci_noisy_view `
  --runs 5
```

## 当前结论

可靠性加权方法在海南数据 K=2 上有小幅改善，但在 UCI 公开基准上没有超过等权融合，因此已排除作为算法创新主线。推荐继续发展多视图冲突分析、稳定群体发现、关系网络外部验证和可视化系统组成的应用型论文路线。

