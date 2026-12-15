---
name: plot-agent
description: 制作、检查或修整科研数据图时使用：提供视觉规范、色板管理、PDF/源码静态检查（plotagent.figure_lint）与无损去白边，并配套 SFL 图库选图。不用于机制示意图生图、幻灯片排版或上游组学建模。
license: MIT
compatibility: 核心检查与桥接能力支持 Windows、macOS、Linux（Python 3.10+）；PDF 矢量检查需单独安装 PyMuPDF，无损去白边可选 pdfCropMargins，图库检索可选配套开源 Scientific Figure Library（SFL）。
metadata:
  version: "1.0.0"
  category: scientific-research
---

# PlotAgent

`plot-agent` 负责科研数据图的视觉规范、色板注册表、PDF/源码静态质检和无损去白边，并与本地开源图库 **Scientific Figure Library（SFL）** 协同工作。未连接 SFL 时，也可单独使用规范约束、Linter 与去白边功能。

## 按需读取参考资料

| 使用场景 | 何时读取 | 文档位置 |
|---|---|---|
| 确定期刊排版基线、配色持久化、各图型表达细节与修图边界 | 新建或精修论文图前 | [科研视觉规范与交付自查](references/cell-figure-guidelines.md) |
| 明确图型选择前的数据口径、物理尺寸、缩放字号、图内 `plot legend` 与汇报版式 | 估算画布、调整图例或制作汇报版时 | [尺寸比例与图内图例规范](references/content-layout-and-guides.md) |
| 根据数据结构确定几何图型，或组配中英文关键词检索图库 | 需要按数据形态选图时 | [22 类几何图型与检索词表](references/figure-taxonomy-22.md) |
| 安装 SFL、导入开源 Bizard 案例或接入个人脚本库 | 初次搭建或扩充本地图库时 | [SFL 与 Bizard 生态接入指南](references/sfl-ecosystem-guide.md) |

## 四步工作流

### 第一步：选图入口或既有脚本接管

- **已有脚本和出图时**：直接读取当前绘图脚本并打开已导出的图像文件，在保持统计口径、原始数值、分组和阈值完全不变的前提下修改视觉表达，不重走模板检索。
- **新建数据图且已接入 SFL MCP 时**：先确认数据结构与对比关系，对照 [22 类几何图型与检索词表](references/figure-taxonomy-22.md) 组合关键词调用 `figure_library_search`（默认选 `single_panel` 独立单图；仅在用户明确要求组图时选 `multipanel`）。打开并核对候选预览图（`figure_library_get_candidate_images` 或 `figure_library_preview_exact_headless`）后再通过 `plan_materialize` / `apply_materialize` 取用，并在项目自己的脚本中适配真实数据；图库原件保持只读。
- **新建数据图但未接入 SFL 时**：先写清一句话科学结论、单点含义与统计单位，按数据维度挑选对应原生画图函数，参照规范起草脚本。

### 第二步：画布与图例硬规则

- **文字与语言**：图内文字全部用简洁规范的英文，标题相对绘图区居中（ggplot2 设 `plot.title.position = "panel"`，Matplotlib 设 `ax.set_title(..., loc="center")`）；单图坐标轴或分面条已自明时可省略多余大标题。
- **区分图内 `plot legend` 与图外 `figure legend / caption`**：图内的色条、点径和分类键只保留简短英文指标名（如 `Average expression`、`Percent expressed`、`Proportion (%)`）。禁止把代码筛选串、内部阶段缩写（如 `KO + Day3 expr + regulon`、`Stage2 tissue source`、`Mean logCP10K`、`Detected (%)`）、`Fraction (%)` 单位冲突、误差棒或排序说明塞进坐标轴或图内图例；统计定义、样本量、检验方法与作者年份一律留在图外图注段落。
- **禁止画布底注与无依据装饰**：禁止在画布底部或角落印出 `Target pool:`、阈值筛选漏斗、分位数截断或后端状态文字；不把质控计数拆成额外散点形状，也不用 `jet` / `rainbow` 表达连续数值。
- **固定配色与独立导出**：同一课题共用的分类颜色通过具名映射持续复用，不随子集筛选重新抽色；默认逐 panel 独立导出可编辑矢量 PDF（R 用 `cairo_pdf` 或 `svglite` 且禁用 `showtext`，Matplotlib 设 `pdf.fonttype = 42`）和同 layout 的 300 dpi PNG。

### 第三步：运行确定性检查与去白边

对候选脚本与 PDF 运行静态检查：

```bash
python -m plotagent.figure_lint --profile journal_final CANDIDATE.pdf SCRIPT.R
```

- **Tier-1 阻断项（必须修掉才能交付）**：包括矢量文字层缺失（`text_layer_present`、`code_no_showtext`、`code_pdf_fonttype42`）、画布中文、文字彼此重叠或压到矢量线条（`text_overlap`、`text_vector_line_collision`）、文字或墨迹碰边裁切、非规范 `plot legend` / 轴文案、画布底注、字号越界、非无衬线字体及外围白边超标（`no_excessive_whitespace`：单边白边 > 10% 或总外框空白 > 22%）。
- **无损裁白边与重检**：若四周空白超标，先收紧绘图脚本外边距，再执行 `python -m plotagent.trim_whitespace CANDIDATE.pdf --sync-png`（保留矢量文字层和 4 pt 均匀留白）并重跑 `figure_lint`。
- **Tier-2 几何提醒**：同行标签净距过小、纵向压叠或长文本提示等，结合实际画面调整换行与留白。

### 第四步：打开真图核对与交付收口

- 打开导出的 PDF 与 PNG 确认最终呈现：文字清晰可辨、坐标对齐、图例不遮挡数据、配色和点径大小编码准确。技术检查通过不能替代人眼核图；宿主不具备看图能力时如实说明视觉核验未完成。
- 禁止为让检查通过而偷偷缩小字号、裁剪掉有效标签或修改分析数值。
- 交付时简洁列出修改点、保持不变的科学事实、输出文件路径、实际检查结果和任何未验证项。
