# 主标题与图面展示文字顶刊词表（禁“草台班子”自定义词）

本文件规定**数据格式化 → 图面展示文字**的强制转换规则，彻底废除早期「每张图保留一行加粗主标题」的旧习惯，消除汇报句式标题、数据库原始下划线串、后端列名泄漏与自造自定义指标。

---

## 1. 顶部主标题零“草台班子”铁律

- **默认不写主标题（`OMIT` / `title = NULL`）**：单面板的坐标轴、分面条或图例已自明时，一律不加顶部大标题；完整结论句、对比口径与样本量一律归入图外 **`figure legend / caption`**。
- **唯一允许顶部短标的场景**：多张并排子图共享相同坐标轴、仅靠轴标无法区分主角对象（单基因、单谱系、单队列、单组织）时，只写 **1–3 词纯名词对象标识**：
  - 合规示例：`*GENE*`、`CD8+ T cells`、`TCGA-BRCA`、`Tumors`；
  - 排版铁律：**常规字重（`plain` / `normal`，严禁加粗）**、`≤ 33` 字符、水平居中于绘图区（`plot.title.position = "panel"` / `loc = "center"`）。
- **硬禁 4 类“草台班子”主标题**：

| 违规类型 | 反例（拦截） | 正例 / 修法 |
|---|---|---|
| **1. 汇报 / 陈述句式** | `Comparison of CAF proportions across groups`、`Distribution of ...`、`Differential expression of ...`、`Correlation between ...`、`Association of ...`、`Enrichment analysis of ...`、`Top 10 enriched pathways in ...`、`Overview / Landscape / Summary / Profiling / Validation of ...`、`... proportion comparison` | **直接省略主标题（`title = NULL`）**；若为同轴多子图消歧，仅留对象短标（如 `Fibroblasts`） |
| **2. 软件 / 算法名占题** | `CellChat signaling network`、`Seurat UMAP clustering`、`WGCNA module heatmap`、`SCENIC regulon activity`、`CopyKAT ploidy results` | 省略主标题，轴标/图例用纯生物学量（`Signaling pathway`、`UMAP 1`/`UMAP 2`、`Module score`、`Regulon activity`、`Inferred ploidy (%)`），软件名移入图注 |
| **3. 标题塞参数/缩写/结论** | `Fib01 vs Fib02 (n = 7)`、`Macrophage fraction is higher in NR (P < 0.01)` | 去掉 `(n = ...)`、`vs`/`vs.`、`P < ...` 与结论动词；样本量、检验方法与结论移入图外 `figure legend / caption` |
| **4. 副标题与图内说明段落** | `subtitle = "n = 6 per group"`、画布顶部/底部方法注脚 | 全部清空（`subtitle = NULL`、`caption = NULL`） |

---

## 2. 数据格式化 → 图面展示文字的顶刊实证字典

写 `labs()`、`xlab()`、`ylab()`、`Legend()` 或 `set_xlabel()` / `set_ylabel()` 前，**必须把后端列名、原始数据库 ID 与临时标签显式映射为真实高水平期刊规范词**，严禁把数据框字段名直接印上画布。

| 场景类别 | ❌ 草台班子 / 自定义词（禁） | ✅ 真实顶刊规范词（推荐） | 公开实证出处 |
|---|---|---|---|
| **1. 顶部短标** | `Macrophage proportion comparison`、`Top 10 pathways` | 省略；消歧时仅 `Macrophages`、`*GeneA*`、`Tumors` | *Cancer Cell* 2024–2025 常规单图 |
| **2. 表达量与气泡热图** | `Mean logCP10K`、`Avg. expr`、`Detected (%)`、`Pct expr`、`Fraction of cells (%)` | 表达：`Average expression`、`Mean expression` 或 `Z-score`；比例：`Percent expressed`、`Percentage`（0–100%）或 `Fraction of cells`（0–1）；全稿只选 1 套不混用 | *Cancer Cell* 2024 `doi:10.1016/j.ccell.2024.08.020` Fig. 3 |
| **3. 差异表达** | `avg_log2FC`、`log2FC`、`p_val_adj`、`padj_val`、`Upregulated DEGs` | `log₂ fold change`（R `cairo_pdf` 用 `paste("log"["2"], " fold change")`）、`−log₁₀(Padj)`；分组键用 `Up` / `Down`（或 `Upregulated` / `Downregulated`） | *Cancer Cell* 2024 `doi:10.1016/j.ccell.2024.08.020` Fig. 2 |
| **4. 比例与富集偏好** | `cell_prop`、`Fraction (%)`、`Cell ratio`、`cluster_freq` | `Proportion (%)`、`Ro/e`（观察/期望比值，方向解释写入图注） | *Cancer Cell* 2024 Fig. 2；*Cancer Cell* 2025 `doi:10.1016/j.ccell.2025.06.020` Fig. 3A |
| **5. 通路与基因集名格式化** | `HALLMARK_EPITHELIAL_MESENCHYMAL_TRANSITION`、`GOBP_NEUTROPHIL_CHEMOTAXIS`、`KEGG_...`、`REACTOME_...` | **剥离全大写库前缀与下划线**，转为规范句子大小写英文：`Epithelial–mesenchymal transition`、`Neutrophil chemotaxis`（多库混排时至多尾注 `[GOBP]`，库来源写图外图注） | *Cancer Cell* 2024 `doi:10.1016/j.ccell.2024.08.020` Fig. 2 |
| **6. 评分、调控子与 TF** | `custom_risk_score`、`TF_act`、`*TF1* (+)`、`NFIB_regulon`、`AUC_val` | `Pathway activity score`、`Signature score`、`Module score`、`Regulon activity`、`z score`；人类基因斜体，调控子正体无空格 `NFIB(+)`（`parse = FALSE`） | *Cancer Cell* 2024 `doi:10.1016/j.ccell.2024.08.020` Fig. 3 |
| **7. 临床、生存、森林与评估** | `HR (95%CI)`、`OR_adj`、`FPR`、`TPR`、`OS_prob`、`Standardized beta (95% CI)` | `Hazard ratio (95% CI)`、`Odds ratio (95% CI)`、`Standardized β`、`1 − Specificity`、`Sensitivity`、`Overall survival probability`、`Time (months)` | *Cancer Cell* 2024 Fig. 3；通用医学出版规范 |
| **8. 降维、亚群与统计符号** | `Harmony UMAP 1`、`Seurat UMAP_2`、`Fib01 (ECM-high, QC)`、`vs.`、`+1.32`、`n.s.` | `UMAP 1` / `UMAP 2`（或 `UMAP_1` / `UMAP_2`）；纯净亚群名（如 `c05 PI16+ Fib` 或 `Fib01`）；比较词 `versus`、真负号 `−`、去前导 `+`、热图非显著格留白不印 `n.s.` | *Cell* 2023–2024 & *Cancer Cell* 2024–2025 |
| **9. 轴标筛选计数（`Top N`）** | `Top 15 non-responder CAF ligands`、`Top 18 genes`、`Top 10 enriched pathways` | 剥离 `Top N` 筛选计数，仅保留纯对象名（`Prioritized CAF ligand`、`Gene`、`Enriched pathway`），具体条数移入图外 `figure legend / caption` | *Cell* / *Cancer Cell* 常规排版 |

---

## 3. 零自定义指标、零装饰小图案、零多余注释与术语边界

1. **禁止自定义指标与装饰小图案**：
   - 不自造无顶刊先例的复合指标或拼接评分名称；
   - 不在画布上放置装饰图标、表情符号、自定义徽章、箭头说明框、后台分级条（`Tier A/B/C`）、角落统计摘要盒，也不把质控计数/阈值分支擅自编码成额外散点形状（如十字/三角）。
2. **严格锁死中英文术语，绝不混称**：
   - 图内画布里的色条、点径标尺与分类键，一律称为 **`plot legend`**（图内图例）；
   - 图外说明文字、样本量、检验方法、误差定义与结论解释，一律称为 **`figure legend / caption`**（图外图注）；
   - 严禁写成含混的 `plot legend/caption` 或把图外说明塞进图内。

---

## 4. 写绘图代码前 5 问自检（15 秒核对）

1. 坐标轴、分面条或图例已经自明吗？→ 是则删主标题（`title = NULL`）。
2. 确需顶部短标时，是否仅 1–3 词常规字重纯名词对象（无加粗、无 `Comparison of`/`Top 10`/`vs`/`n =`）？
3. 所有通路名、轴标与图例条目是否已剥离 `HALLMARK_`/`GOBP_`/`KEGG_`/`REACTOME_` 及 `snake_case` 后端字段？
4. 所有统计方法、样本量、软件名、误差棒定义和筛选阈值是否已全部移出画布、写入图外 `figure legend / caption`？
5. 每个图面英文词是否都能对照本表或实际渲染查看过的顶刊原页（`real-paper-benchmarks.md`）找到出处，而不是临场自造？
