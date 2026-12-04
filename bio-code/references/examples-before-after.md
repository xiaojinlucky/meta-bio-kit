# 正反脚本范例（合成基准场景）

上级入口：[SKILL.md](../SKILL.md)。以下示例均采用拟真单细胞基准场景，展示如何将「大泥球单脚本」改写为限速计算与绘图分离的线性命令式研究脚本。

## 1. R / Seurat：单脚本混写 vs 分步落盘与绘图分离

### 反例（禁止写法）

同时包含清工作区、装包、两个耗时计算步骤与出图，无检查点落盘，使用 `showtext` 转轮廓字体并在画布底部泄露筛选规则：

```r
rm(list = ls())
install.packages("Seurat")
library(Seurat); library(ggplot2); library(showtext); showtext_auto()
obj <- readRDS("demo_sc_qc.rds")
obj <- SCTransform(obj) |> RunPCA() |> RunHarmony("sample_id")
markers <- FindAllMarkers(obj, only.pos = TRUE)
p <- DotPlot(obj, features = head(markers$gene, 10)) + labs(caption = "filtered: padj < 0.05; n_cells >= 50")
ggsave("dotplot.pdf", p)
```

### 正例：第一部分限速步骤 1——批次整合与聚类落盘（`01_harmony_cluster.R`）

```r
# 作用：对示例单细胞对象执行标准化、PCA、Harmony 批次整合与聚类并落盘完整对象
# 运行环境：conda 环境 r-sc（项目根目录运行）
# 输入：data/demo_sc_qc.rds；输出：results/01_clustered.rds
# 路线：Step1 读入与前后实数核对 -> Step2 标准化与整合聚类 -> Step3 落盘检查点

library(Seurat)
library(harmony)

# Step1. 读入质控后对象并做样本核对 ----
seu <- readRDS("data/demo_sc_qc.rds")  # 行：基因，列：细胞；counts 与 data 层已就绪
print(dim(seu))
print(table(seu$condition, seu$sample_id))

# 过滤极低特征细胞前/后维度对照，确认未误删样本组
seu_sub <- subset(seu, subset = nFeature_RNA >= 300)
print(ncol(seu))
print(ncol(seu_sub))
seu <- seu_sub

# Step2. 标准化、降维与 Harmony 批次整合（30 个主成分为本项目固定口径） ----
n_pcs <- 30
cluster_res <- 0.4
set.seed(42)

seu <- NormalizeData(seu)
seu <- FindVariableFeatures(seu, nfeatures = 2000)
seu <- ScaleData(seu)
seu <- RunPCA(seu, npcs = n_pcs, verbose = FALSE)

seu <- RunHarmony(seu, group.by.vars = "sample_id", dims.use = 1:n_pcs)
seu <- RunUMAP(seu, reduction = "harmony", dims = 1:n_pcs)
seu <- FindNeighbors(seu, reduction = "harmony", dims = 1:n_pcs)
seu <- FindClusters(seu, resolution = cluster_res)
print(table(Idents(seu)))

# Step3. 保存完整聚类对象检查点（不做下游画图截断或格式化） ----
saveRDS(seu, "results/01_clustered.rds")
```

### 正例：第一部分限速步骤 2——全群差异标记计算与全表落盘（`02_find_markers.R`）

```r
# 作用：读取聚类检查点计算全群差异标记基因，落盘未截断全量统计表
# 运行环境：conda 环境 r-sc（项目根目录运行）
# 输入：results/01_clustered.rds；输出：results/02_markers_all.tsv

library(Seurat)

# Step1. 读入聚类检查点并核对分群数 ----
seu <- readRDS("results/01_clustered.rds")
print(table(Idents(seu)))

# Step2. 执行全群 Wilcoxon 差异检验并保留全量原始结果表 ----
markers_all <- FindAllMarkers(seu, only.pos = TRUE, min.pct = 0.25, logfc.threshold = 0.25)
print(dim(markers_all))
print(head(markers_all[, c("cluster", "gene", "avg_log2FC", "p_val_adj")], 10))
write.table(markers_all, "results/02_markers_all.tsv", sep = "\t", quote = FALSE, row.names = FALSE)
```

### 正例：第二部分——提取内容、准备 plot data 与出图（`03_plot_top_markers.R`）

```r
# 作用：从限速检查点提取显著基因并格式化 Top3 plot data，导出矢量点图
# 运行环境：conda 环境 r-sc（秒级重绘脚本，调图或改展示个数不重跑上游计算）
# 输入：results/01_clustered.rds，results/02_markers_all.tsv；输出：figures/fig1_markers.pdf/png

library(Seurat)
library(ggplot2)

pt_to_lwd <- function(pt) pt / (ggplot2::.pt * 0.75)

# Step1. 读取限速步骤落盘数据并提取、格式化 plot data ----
seu <- readRDS("results/01_clustered.rds")
markers_all <- read.delim("results/02_markers_all.tsv", stringsAsFactors = FALSE)
sig_markers <- markers_all[markers_all$p_val_adj < 0.05, ]  # 仅在绘图层做展示筛选

sig_sorted <- sig_markers[order(sig_markers$cluster, -sig_markers$avg_log2FC), ]
by_cluster <- split(sig_sorted, sig_sorted$cluster)
top_genes <- unique(unlist(lapply(by_cluster, function(df) head(df$gene, 3)), use.names = FALSE))
print(length(top_genes))

# Step2. 绘图并按出版规格导出可编辑 PDF 与 300 dpi PNG ----
p <- DotPlot(seu, features = top_genes, cols = c("#E6EEF5", "#B2182B")) +
  labs(title = "Cluster marker expression", x = NULL, y = NULL) +
  theme_classic(base_family = "Arial", base_size = 9) +
  theme(
    axis.text.x = element_text(size = 8, angle = 45, hjust = 1, colour = "#222222"),
    axis.text.y = element_text(size = 9, colour = "#222222"),
    plot.title = element_text(size = 10, face = "plain", hjust = 0.5),
    plot.title.position = "panel",
    plot.margin = margin(3, 3, 3, 3, unit = "pt"),
    axis.line = element_line(linewidth = pt_to_lwd(0.75))
  )

ggsave("figures/fig1_markers.pdf", p, device = grDevices::cairo_pdf, width = 140, height = 85, units = "mm")
ggsave(
  "figures/fig1_markers.png", p, device = grDevices::png, type = "cairo",
  width = 140, height = 85, units = "mm", dpi = 300
)
```

### 正例：集群单作业顺序串联脚本（`run_pipeline.sbatch`）

顺序脚本放入同一份 Slurm 作业依次执行，不拆碎提交并发作业：

```bash
#!/bin/bash
#SBATCH --job-name=sc_markers
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=02:00:00

Rscript scripts/01_harmony_cluster.R && Rscript scripts/02_find_markers.R && Rscript scripts/03_plot_top_markers.R
```

---

## 2. Python / Scanpy：过度抽象 vs 线性紧凑拆步

### 反例（禁止写法）

为了 30 行逻辑建类包装器、强行把简单的读入和重命名拆成多行、且计算与出图混在同一文件并使用 `jet` 色阶：

```python
class AnalysisPipelineManager:
    def __init__(self, path):
        self.path = path
    def run_all(self):
        adata = sc.read_h5ad(self.path)
        sc.tl.rank_genes_groups(adata, groupby="condition")
        plt.imshow([[1, 2], [3, 4]], cmap="jet")
        plt.savefig("out.pdf")
```

### 正例：`01_rank_genes.py` 与 `02_plot_volcano.py`

```python
# 作用：计算处理组与对照组的细胞级差异基因，落盘完整结果表供下游出图
# 运行环境：Python 3.11 + scanpy（项目根目录运行）
# 输入：data/demo_adata.h5ad；输出：results/01_ranked.h5ad，results/01_deg.csv

import scanpy as sc
import pandas as pd

# Step1. 读入 AnnData 并确认观测分组（行为细胞，列为基因；X 为 log1p 标准化矩阵）
adata = sc.read_h5ad("data/demo_adata.h5ad")
print(adata.shape)
print(adata.obs["condition"].value_counts())

# Step2. 运行 Wilcoxon 差异检验并提取全量统计表
sc.tl.rank_genes_groups(adata, groupby="condition", groups=["treated"], reference="control", method="wilcoxon")
deg_raw = sc.get.rank_genes_groups_df(adata, group="treated")
deg_df = deg_raw.rename(columns={"names": "gene", "logfoldchanges": "log2fc", "pvals_adj": "padj"})
print(deg_df.head(5))

# Step3. 落盘计算检查点与完整结果表
adata.write_h5ad("results/01_ranked.h5ad")
deg_df.to_csv("results/01_deg.csv", index=False)
```

```python
# 作用：读取差异分析检查点，整理显著上下调分类并导出紧凑火山图
# 运行环境：Python 3.11 + matplotlib（轻量绘图脚本）
# 输入：results/01_deg.csv；输出：figures/fig2_volcano.pdf/png

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

plt.rcParams.update({
    "font.family": "Arial", "font.size": 9,
    "axes.linewidth": 0.75, "axes.spines.top": False, "axes.spines.right": False,
    "pdf.fonttype": 42, "ps.fonttype": 42,
})

# Step1. 读取上游差异表并按科学语义归类（plot data 准备）
deg = pd.read_csv("results/01_deg.csv").dropna(subset=["log2fc", "padj"]).copy()
deg["neg_log10_padj"] = -np.log10(deg["padj"].clip(lower=1e-300))

deg["direction"] = "Not significant"
deg.loc[(deg["padj"] < 0.05) & (deg["log2fc"] >= 0.5), "direction"] = "Upregulated"
deg.loc[(deg["padj"] < 0.05) & (deg["log2fc"] <= -0.5), "direction"] = "Downregulated"
print(deg["direction"].value_counts())

# Step2. 固定语义配色绘图并紧凑导出矢量 PDF 与 PNG
palette = {"Upregulated": "#D55E00", "Downregulated": "#0072B2", "Not significant": "#B0B0B0"}
fig, ax = plt.subplots(figsize=(90 / 25.4, 75 / 25.4), layout="constrained")
for label in ["Not significant", "Downregulated", "Upregulated"]:
    sub = deg[deg["direction"] == label]
    ax.scatter(
        sub["log2fc"], sub["neg_log10_padj"],
        s=8, c=palette[label], label=label, edgecolors="none", alpha=0.8,
    )

ax.set_title("Treated vs Control", loc="center", fontsize=10, fontweight="normal", pad=6)
ax.set_xlabel("log2 fold change")
ax.set_ylabel("-log10 adjusted P")
ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.18), ncols=3, frameon=False)
fig.savefig("figures/fig2_volcano.pdf", bbox_inches="tight", pad_inches=0.04)
fig.savefig("figures/fig2_volcano.png", dpi=300, bbox_inches="tight", pad_inches=0.04)
```

---

## 3. 既有长脚本无损整理（补大纲与中文注释）

### 整理前（无大纲、无输入输出说明）

```r
library(dplyr)
tbl <- read.delim("results/01_deg_all.tsv")
sig <- tbl %>% filter(padj < 0.05, abs(log2FoldChange) >= 1.2) %>% arrange(padj)
write.table(sig, "results/02_deg_sig.tsv", sep = "\t", quote = FALSE, row.names = FALSE)
```

### 整理后（仅补可读入口、Positron/RStudio 大纲与中文意图注释，逻辑/阈值/路径 100% 不变）

```r
# 作用：从全量差异分析表按固定阈值筛选显著基因并导出结果表
# 运行环境：R 4.4（项目根目录运行）
# 输入：results/01_deg_all.tsv；输出：results/02_deg_sig.tsv

library(dplyr)

# Step1. 读取全量差异分析结果 ----
tbl <- read.delim("results/01_deg_all.tsv")

# Step2. 沿用既有阈值（padj < 0.05 且 |log2FC| >= 1.2）筛选并按显著性排序 ----
sig <- tbl %>% filter(padj < 0.05, abs(log2FoldChange) >= 1.2) %>% arrange(padj)

# Step3. 写出筛选后显著基因表（保持原路径不变） ----
write.table(sig, "results/02_deg_sig.tsv", sep = "\t", quote = FALSE, row.names = FALSE)
```
