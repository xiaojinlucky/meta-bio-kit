# 真实文献对标与防空中楼阁协议（Zero Air-Castle Protocol）

本文件规定在开展科研数据可视化、细胞注释图设计、`plotdata` 准备审核或双轮顶刊视觉精修时，如何以**真实已发表高水平期刊原图、原始 Marker 表与实测色板**为依据，彻底杜绝大模型凭模糊印象编造「顶刊通常这样画」的空中楼阁式判断。

---

## 1. 零空中楼阁铁律与出版商 PDF 栅格陷阱

### 1.1 实测发现：出版商 PDF 正文图件大多是内嵌栅格图

对 *Cell*、*Cancer Cell*、*Cell Metabolism*、*Science*、*Nature Cell Biology* 与 *Gut* 共 12 篇已发表 PDF 的实测检查显示：**绝大多数论文的正文 Figure 面板以栅格图嵌入 PDF**，直接运行纯文本抽取（`get_text()` / `pdftotext`）在图区常常只返回 `0` 个矢量文字 Span，仅能读到图外的 Figure Caption（少数保留矢量图区的文章如 *Cancer Cell* 2024 `doi:10.1016/j.ccell.2024.08.020` 例外）。

因此：
- **严禁**仅凭 PDF 纯文本抽取结果推断原图的轴标、色条、图例位置或排版风格；
- **严禁**凭大模型记忆宣称「*Cell*/*Nature*/*Science* 通常这样处理」而拿不出实际查阅的论文出处。

### 1.2 强制落锚与诚实降级规则

1. **有真实参考资料时必须实查并引出处**：
   - 对标布局、图例、字号与配色时，必须将参考 PDF 目标页渲染为 **`160–180 dpi` PNG**（或查阅已渲染的原页裁片）后**目视查看原图**并对照原文图注；
   - 对标细胞注释、亚群命名、Marker 基因或特征签名时，必须直接读取已发表补充表（`.xlsx` / `.csv` / `.tsv`）或原图与图注；
   - 在审校报告、台账或绘图脚本注释中附带可追溯出处：`[Journal Year, DOI, Fig. X Panel Y]`（表格则注明表名或 Sheet）。
2. **无法取得或尚未目视真实原页时强制降级标注**：
   - 必须显式标出 **`UNBENCHMARKED_PROVISIONAL`**，说明当前规则来自一般排版常识而非已核验的具体论文原图，严禁伪装成已核实的期刊惯例。

---

## 2. 三类可视化参考资料检索桶与渐进披露顺序

> **职责边界**：细胞注释算法、Marker 基因挑选以及分析/MVP 路线规划归上游规划、主线梳理技能与项目外部参考库路由管理，本文件**仅聚焦可视化、`plotdata` 口径、注释图展示规范与实测配色强落锚**。

在动手新建图表、配置配色或启动审校前，先按分层索引策略（**先看目录路由 → 再按关键词/图型过滤出 Top 3–5 条 → 最后只打开/渲染目标 1–3 页**）精准检索以下 3 类可视化参考桶（**严禁**整库 PDF 全量喂入上下文）：

| 检索桶 | 典型真实资产 | 解决什么问题 |
|---|---|---|
| **1. 同图型高水平原图与 `plotdata` 范式（含注释图展示规范）** | 近年 CNS 正刊及主要子刊同数据结构研究与典型谱系图谱 PDF | 校准图型编码、坐标轴与 `plot legend` 表达、`plotdata` 统计口径，以及「UMAP + 气泡热图 + 比例图」与亚群命名排版 |
| **2. 团队自身已发表目标期刊论文** | 团队已见刊的同领域高水平论文 PDF | 校准图面术语习惯、组别对比视觉尺度与图外 `Figure Legend` 颗粒度 |
| **3. 真实论文实测提取的色板库 / SFL 原型** | 附论文 DOI、Figure 与取色精度标记的实测色板目录（按类型/色数过滤）+ 本地 SFL 图鉴 | 优先基于实测色板按本课题真实对象具名映射（原论文细胞名仅作溯源），不凭空编造 HEX |

---

## 3. 已核验的顶刊实证基准速查

以下条目均来自真实已发表论文的 PDF 矢量文字 Span、Figure Caption 或原文结构提取（公开期刊与 DOI 可直接溯源）：

### 3.1 图内高频规范英文表达、符号与编码

| 规范维度 | 已实测/核验的发表级写法 | 实证来源（公开期刊 / DOI / 图号） |
|---|---|---|
| 常用轴标与图内图例词表 | `Proportion (%)`、`Z−score`、`−log10(Padj)`、`Log2(Fold change)`、`Hazard Ratio (95% CI)`、`Mean expression`、`Fraction of cells`、`Regulon activity`、`Pathway activity score`、`UMAP_1` / `UMAP_2`（注意同一套图内表达比例词表统一选 1 种，不混用） | *Cancer Cell* 2024, `doi:10.1016/j.ccell.2024.08.020`, Fig. 2–3（PDF 矢量 Span 实测） |
| 调控子与基因排版 | 人类基因符号斜体；转录因子调控子活性正体无空格单串，如 `NFIB(+)` | *Cancer Cell* 2024, `doi:10.1016/j.ccell.2024.08.020`, Fig. 3（PDF 矢量 Span 实测） |
| 显著性点径编码与图注要素 | 气泡点径直接编码 `−log10(p value)` 或表达比例，图注写明检验方向（如 `Unpaired, two-sided Wilcoxon test`）及样本/点位数量 | *Cancer Cell* 2025, `doi:10.1016/j.ccell.2025.06.020`, Fig. 4A；*Cancer Cell* 2025, `doi:10.1016/j.ccell.2025.01.007`, Fig. 4C |
| 组织/分组富集偏好图 | `Ro/e` 双向棒棒糖图表达不同亚群在分组间的相对富集偏好 | *Cancer Cell* 2025, `doi:10.1016/j.ccell.2025.06.020`, Fig. 3A |
| 比例检验与多重校正描述 | 箱线图比较亚群在明确母群（如 `in total CD45+ immune cells`）中的占比，图注声明 Benjamini-Hochberg 校正 Wilcoxon 检验 | *Cell* 2025, `doi:10.1016/j.cell.2025.03.018`, Fig. 2–3；*Cell* 2021, `doi:10.1016/j.cell.2021.01.010`, Fig. 2 |

### 3.2 单细胞谱系亚群命名与注释主线范式

| 范式类别 | 实证命名格式示例（无后端调试括号） | 实证来源（公开期刊 / DOI） |
|---|---|---|
| `<id>_<Lineage>_<Marker>` | `c01_Bn_TCL1A`、`c08_ABC_FCRL4`、`c12_Bgc_LZ-like`、`c17_PC_IGHA` | *Cell* 2024, `doi:10.1016/j.cell.2024.06.038`, Fig. 1 & 3 |
| `<id>-<Marker>` | `c6-DNAJB1` | *Cell* 2023, `doi:10.1016/j.cell.2023.07.034`, Fig. 3 |
| `<id> <Marker>+ <Lineage>` | `c05 PI16+ Fib`、`c09 CTNNB1+ Fib`、`LRRC15+ CAF (c04)` | *Cancer Cell* 2024, `doi:10.1016/j.ccell.2024.08.020`, Fig. 3 |
| 功能前缀命名 | `pan-myCAF`、`pan-dCAF`、`pan-iCAF`、`pan-nCAF`、`pan-pCAF` | *Clin Cancer Res* 2021（Galbo et al.）, Fig. 2 |
| 注释主线标配组合 | UMAP 亚群图 + Marker 气泡热图（颜色 = 平均表达、点面积 = 表达比例）+ 患者/分组级比例图（分母全集明确）；泛癌 T 细胞与髓系基准分别参见 *Science* 2021 与 *Cell* 2021 | *Science* 2021, `doi:10.1126/science.abe6474`；*Cell* 2021, `doi:10.1016/j.cell.2021.01.010`；*Gut* 2024, `doi:10.1136/gutjnl-2023-330243`, Fig. 2；*Cell Metabolism* 2024, `doi:10.1016/j.cmet.2024.03.015`, Fig. 3；*Cell Metabolism* 2025, `doi:10.1016/j.cmet.2025.10.015`, Fig. 5–6；*Nature Cell Biology* 2025, `doi:10.1038/s41556-025-01667-0` |

### 3.3 实测论文色板的取色精度与复用边界

从已发表论文 PDF 构建或复用配色库时，须守住 3 条追溯边界：
1. **区分取色精度**：明确标记色值是来自 PDF 矢量对象精确 RGB（`pdf_vector_rgb_8bit`）还是栅格图像抗锯齿/JPEG 近似（`published_raster_estimate`），后者不得冒称作者源码原始 HEX；
2. **中性编号、按本课题重新具名绑定**：共享色板内使用 `C01` / `C02` 等中性键或顺序锚点 `A01`–`A05`；原论文的细胞类型/组别名称仅作溯源字段，不强制要求本课题沿用原生物学映射；
3. **分类与定量严格隔离**：离散分类板不可直接插值作连续色条；发散色带仅用于具有明确零中心或参考基线的差值/Z-score。

---

## 4. 通用参考页快照脚本模板（`pymupdf`，160 dpi + 索引表）

新建图前或启动双轮盲审前，可用以下标准 Python 片段从本地参考 PDF 只读导出目标原页 PNG 与索引表，供 Agent 或审稿人直接目视对标：

```python
from pathlib import Path
import csv
import pymupdf

# 按实际任务填入本地只读参考 PDF、1-based 页码与图号说明
targets = [
    # (Path("path/to/paper.pdf"), 3, "Fig 1", "UMAP and major lineage palette"),
]
out_dir = Path("./ref_snapshots")
out_dir.mkdir(parents=True, exist_ok=True)

rows = []
for pdf_path, page_1based, fig_label, note in targets:
    doc = pymupdf.open(str(pdf_path))
    pix = doc[page_1based - 1].get_pixmap(dpi=160, alpha=False)
    png_name = f"{pdf_path.stem[:40]}_p{page_1based:02d}.png"
    pix.save(str(out_dir / png_name))
    doc.close()
    rows.append([pdf_path.name, page_1based, fig_label, note, png_name])

with (out_dir / "REF_SNAPSHOT_INDEX.tsv").open("w", encoding="utf-8", newline="") as f:
    w = csv.writer(f, delimiter="\t")
    w.writerow(["source_pdf", "page_1based", "figure", "note", "snapshot_png"])
    w.writerows(rows)
```
