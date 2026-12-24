# 科学表达与轻量出图导出默认

上级入口：[SKILL.md](../SKILL.md)。当分析脚本需要导出科研数据图或重绘现有图表时读取本规范，落实前后端表达分离、跨图视觉协调与可编辑矢量导出。

## 1. 科学表达与后端实现分离

图、图例、坐标轴与汇总表应使用研究问题所属领域的通用学术语言，不得把程序内部处理细节泄露成展示语义：

- **逐 Panel 硬性门禁——严格区分图内图例（`plot legend`）与图外图注（`figure legend / caption`），使用顶刊语义标签（`audit_bio_script.py` 硬拦截 `FAIL: plot_nonstandard_legend_or_axis_text`）**：`plot legend` 专指画布内的色条标题、点径标尺与分类图例，每张 panel 的 `plot legend`、坐标轴与分面文字都必须简短、规范、符合领域通用学术英语（如 `Average expression`、`Percent expressed`、`Percentage`、`Proportion (%)`、`GeneActivity (Z-score)`、`Modality`、`Upregulated` / `Downregulated` / `Not significant`）；硬性禁止把内部布尔状态、筛选标记、过程词、脚本拼接公式串或单位冲突写进图内图例或坐标轴（如 `is_kept`、`flag_pass`、`KO + expr + regulon`、`KO + expr only`、`Stage 2 tissue source`、`Mean logCP10K`、`Detected (%)`、`Fraction of cells (%)`、`Positive (3/3)`、`(S2 peak)`），条目或轴标已自明时省略冗余图例标题与冗余顶部主标题。误差棒/置信区间定义（`mean ± s.e.m.`、`95% CI`）、排序规则（`ordered/ranked by ...`）、作者年份（`in Smith 2025`）与归一化口径统一写入图外 `figure legend / caption`，绝不塞进坐标轴或图内图例。
- **画布内零方法注脚、零自定义指标/小图案与零原始字段泄漏**：严禁在图面顶部副标题、底部或边角放置参数说明、筛选漏斗、截断提示或软件状态注脚（例如 `filter_status: ...`、`score >= 0.5`、`clipped to quantiles`、`n_cells < 50`、`padj < 0.05`）；严禁把原始数据库全大写下划线通路名（`HALLMARK_*`、`GOBP_*`、`KEGG_*`、`REACTOME_*`）、后端 `snake_case` 列名、软件名、自造复合指标或装饰小图案/质控阈值改形状编码带上画布。全部方法细节、样本量与参数口径写在图外 `figure legend / caption`、正文方法区或运行日志中。
- **区分缺失、未检验与真实零值**：不把 `NA`、未检测、未达显著混同为零值，需要时在图注与图例中明确标注 `NA` 含义；不因对话中讨论过某个基因或细胞群就自动为其添加高亮边框、箭头或特殊色。

## 2. 视觉协调、具名配色与排版默认

整组图长期风格一致优先于单张局部修饰：

- **简洁画布与字重**：默认纯白背景（`#FFFFFF`）、深炭黑文字（`#222222`），关闭冗余网格线与顶/右边框；普通文字与主标题均保持常规字重（normal/plain），不随意加粗堆砌层次。
- **标题按需省略、极简且对齐绘图区**：多子图或坐标轴/分面已自明时优先省略冗余顶部主标题；确需保留独立图件主标题时，顶部仅放极简英文短语（概括对象与比较，不堆砌方法、样本量或 P 值），且水平居中于**数据绘图区**而非整张含图例画布（Matplotlib 用 `ax.set_title(..., loc="center")`；ggplot2 用 `plot.title.position = "panel"` 与 `hjust = 0.5`）。若目标期刊要求总标题另置于稿末图注，则按投稿阶段将标题移出画布。
- **具名配色锁定语义**：用 R 具名向量或 Python 字典将颜色绑定到规范对象名（如 `cell_type -> hex`），不按过滤后的因子顺序或列表切片位置取色；少类别优先选用色盲友好离散色板（如 Okabe–Ito 起点 `#0072B2`、`#E69F00`、`#009E73`、`#D55E00`、`#CC79A7`、`#56B4E9`），缺席类别只隐藏图例项而不重排其余颜色。
- **定量色阶有序且避免红绿/彩虹**：单向非负强度采用感知均匀色阶（如 `viridis`），带真实零中心的正负效应采用蓝—浅灰白—红发散色阶并固定上下限含义，禁止使用 `jet`、`rainbow` 或 `hsv`；只有单位、变换与可比区间一致时才跨图共用色阶。
- **字号与图例几何**：纸图按最终排版尺寸与缩放比例在 `7–12 pt` 间选择（常见正文刻度 `7–9 pt`、轴标题 `8–10 pt`），汇报幻灯片场景须按实际图片框尺寸放大字号，保证投影后正文等效 ≥ 16 pt、刻度/图例 ≥ 14 pt。同一分类的底部图例默认保持单行，并与完整横轴装饰（轴标题与刻度文字）保留 `2–6 pt` 净距；右侧热图色条主体对齐数据矩阵上缘或垂直中心。

## 3. 紧凑矢量导出模板（Python 与 R）

所有定量图形优先导出**可编辑矢量 PDF**（嵌入 TrueType/Type 42 Arial 字体，禁止将文字转为轮廓路径）并同步导出 `300 dpi` PNG 预览；线宽默认参考：轴线 `0.75 pt`、刻度 `0.5 pt`、数据线 `1.0 pt`、误差棒 `0.8 pt`。

### Python / Matplotlib 最小可用片段

```python
import matplotlib.pyplot as plt

plt.rcParams.update({
    "font.family": "Arial", "font.size": 9, "axes.labelsize": 10, "axes.titlesize": 10,
    "xtick.labelsize": 9, "ytick.labelsize": 9, "legend.fontsize": 9,
    "axes.linewidth": 0.75, "xtick.major.width": 0.5, "ytick.major.width": 0.5,
    "lines.linewidth": 1.0, "axes.grid": False, "axes.spines.top": False, "axes.spines.right": False,
    "pdf.fonttype": 42, "ps.fonttype": 42, "svg.fonttype": "none",
})

# width_mm / height_mm 依据实际面板密度确定，不默认机械方形
fig, ax = plt.subplots(figsize=(width_mm / 25.4, height_mm / 25.4), layout="constrained")
# ... 在此处绑定真实数据绘图 ...
# 坐标轴/分面已自明时默认不加主标题；仅多图同轴消歧时加 1–3 词常规字重纯名词对象短标（禁加粗与汇报句式）
fig.savefig("figure.pdf", bbox_inches="tight", pad_inches=0.04)
fig.savefig("figure.png", dpi=300, bbox_inches="tight", pad_inches=0.04)
```

### R / ggplot2 / Seurat 最小可用片段

`ggplot2` 的 `linewidth` 默认单位为 `mm` 换算比例，R `cairo_pdf` 实测 1:1 物理 `pt` 换算使用 `pt / ggplot2::.pt`（禁止多除 `0.75`），并显式设置 `axis.text` 防止 `base_size` 隐式按 `0.8` 比例缩小刻度字号；**禁止加载 `showtext`**。

```r
library(ggplot2)

pt_to_lwd <- function(pt) pt / ggplot2::.pt

# p 为基于真实数据创建的 ggplot / patchwork 对象
# 坐标轴/分面已自明时默认 title = NULL；仅多图同轴消歧时填 1–3 词常规字重纯名词对象短标
p <- p +
  labs(title = NULL, subtitle = NULL, colour = "Condition") +
  theme_classic(base_family = "Arial", base_size = 9) +
  theme(
    text = element_text(face = "plain", colour = "#222222"),
    axis.title = element_text(size = 10),
    axis.text = element_text(size = 9, colour = "#222222"),
    legend.text = element_text(size = 9),
    legend.title = element_text(size = 9),
    plot.title = element_text(size = 10, face = "plain", colour = "#222222", hjust = 0.5),
    plot.title.position = "panel",
    plot.margin = margin(3, 3, 3, 3, unit = "pt"),
    axis.line = element_line(linewidth = pt_to_lwd(0.75)),
    axis.ticks = element_line(linewidth = pt_to_lwd(0.5))
  ) +
  guides(colour = guide_legend(nrow = 1, theme = theme(legend.direction = "horizontal", legend.title.position = "left")))

ggsave("figure.pdf", p, device = grDevices::cairo_pdf, width = width_mm, height = height_mm, units = "mm")
ggsave("figure.png", p, device = grDevices::png, type = "cairo", width = width_mm, height = height_mm, units = "mm", dpi = 300)
```

> 使用 base R、`igraph` 或网络互作图时，先用 `par(mar = c(0.4, 0.4, 1.2, 0.4), oma = c(0, 0, 0, 0))` 收紧页边距；调用 `ComplexHeatmap` 若出现内部临时设备字体警告，可在当前进程按实际可用的 `ArialMT` 注册别名，不改写全局环境配置文件。

## 4. 无损裁切白边与交付前核对

1. **无损紧裁多余外白边**：原生导出后若图像四周仍留有明显空白（影响拼接与 PPT 展示密度），调用标准开源工具 `pdfCropMargins` 对矢量 PDF 无损裁切 `MediaBox`/`CropBox`（保留 3–5 pt 均匀呼吸边，字体矢量与 `pt` 值不受损），再从裁后 PDF 重渲 300 dpi PNG 保持图文一致：
   ```bash
   pdf-crop-margins -p 0 -a -4 -o figure_cropped.pdf figure.pdf
   ```
2. **逐 Panel 硬检并打开实际图件核对**：先确保 `audit_bio_script.py --strict` 对绘图脚本零 `FAIL`（尤其是 `plot_nonstandard_legend_or_axis_text` 与 `plot_showtext_forbidden`），再打开实际导出的 PDF/PNG 确认无冗余大标题（若保留则居中于绘图区）、坐标轴与图内图例（`plot legend`：色条/点径/分类键）文字规范且无脚本缩写/公式串/误差棒或排序说明、图内图例位置对齐且无截断或重叠、颜色映射与全组一致、散点遮挡可控，且修版未改变任何统计样本量、阈值或数值范围。
