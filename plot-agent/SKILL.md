---
name: plot-agent
description: 制作、检查或修整科研数据图时使用：提供画图前 plotdata 顶刊口径审计、真实顶刊参考资料强落锚、两轮 Cell 级视觉精修、视觉规范、色板管理、PDF/源码静态检查（plotagent.figure_lint）与无损去白边，并配套 SFL 图库选图。不用于机制示意图生图、幻灯片排版或上游组学建模。
license: MIT
compatibility: 核心检查与桥接能力支持 Windows、macOS、Linux（Python 3.10+）；PDF 矢量检查需单独安装 PyMuPDF，无损去白边可选 pdfCropMargins，图库检索可选配套开源 Scientific Figure Library（SFL）。
metadata:
  version: "1.4.3"
  category: scientific-research
---

# PlotAgent

`plot-agent` 负责科研数据图的视觉规范、色板注册表、PDF/源码静态质检和无损去白边，并与本地开源图库 **Scientific Figure Library（SFL）** 协同工作。未连接 SFL 时，也可单独使用规范约束、Linter 与去白边功能。

## 按需读取参考资料

| 使用场景 | 何时读取 | 文档位置 |
|---|---|---|
| 审核画图前 `plotdata` 结构口径、对标顶刊执行两轮盲审、或开展 Cell 7 维视觉与图注精修 | 画图前核对 `plotdata` 或成套图件深度审校精修时 | [`plotdata` 准备与双轮顶刊审校规范](references/plotdata-and-visual-audit.md) |
| 对标真实已发表顶刊原图、细胞注释参考表与实测色板（防空中楼阁） | 新建注释图、选配色、审 `plotdata` 或开展顶刊对标前 | [真实文献对标与防空中楼阁协议](references/real-paper-benchmarks.md) |
| 规范主标题取舍、数据格式化展示文字与顶刊学术词表（禁草台班子自定义词） | 写标题、轴标、分面条、通路名或 `plot legend` 前 | [主标题与图面展示文字顶刊词表](references/display-text-lexicon.md) |
| 确定期刊排版基线、配色持久化、各图型表达细节与修图边界 | 新建或精修论文图前 | [科研视觉规范与交付自查](references/cell-figure-guidelines.md) |
| 明确图型选择前的数据口径、物理尺寸、缩放字号、图内 `plot legend` 与汇报版式 | 估算画布、调整图例或制作汇报版时 | [尺寸比例与图内图例规范](references/content-layout-and-guides.md) |
| 根据数据结构确定几何图型，或组配中英文关键词检索图库 | 需要按数据形态选图时 | [22 类几何图型与检索词表](references/figure-taxonomy-22.md) |
| 安装 SFL、导入开源 Bizard 案例或接入个人脚本库 | 初次搭建或扩充本地图库时 | [SFL 与 Bizard 生态接入指南](references/sfl-ecosystem-guide.md) |

## 四步工作流

### 第一步：选图入口或既有脚本接管

- **已有脚本和出图时**：直接读取当前绘图脚本并打开已导出的图像文件，在保持统计口径、原始数值、分组和阈值完全不变的前提下修改视觉表达，不重走模板检索。
- **新建数据图且已接入 SFL MCP 时**：先确认数据结构与对比关系，对照 [22 类几何图型与检索词表](references/figure-taxonomy-22.md) 组合关键词调用 `figure_library_search`（默认选 `single_panel` 独立单图；仅在用户明确要求组图时选 `multipanel`）。打开并核对候选预览图（`figure_library_get_candidate_images` 或 `figure_library_preview_exact_headless`）后再通过 `plan_materialize` / `apply_materialize` 取用，并在项目自己的脚本中适配真实数据；图库原件保持只读。
- **新建数据图但未接入 SFL 时**：先写清一句话科学结论、单点含义与统计单位，按数据维度挑选对应原生画图函数，参照规范起草脚本。
- **真实参考资料强落锚与双轴一致性（聚焦可视化与 `plotdata`，禁空中楼阁）**：本技能只管图型、图面术语、实测配色与 `plotdata` 呈现（不承担上游细胞注释算法或分析/MVP 路线选型）。新建或修订图表前执行**双轴对齐**：① **横向对标文献原图**：按 [真实文献对标与防空中楼阁协议](references/real-paper-benchmarks.md) 先通过目录索引或关键词过滤只取 **Top 3–5 篇**同图型原图或实测色板（禁整库 PDF 全量读入上下文），将目标 1–3 页渲染为 `160–180 dpi` PNG 目视核对并注明 `[Journal Year, DOI, Fig. X]` 出处，未实查时须显式标注 `UNBENCHMARKED_PROVISIONAL`；② **纵向原型锚定统一全课题同图型**：每个常驻图型家族先锁**唯一真实原型**（Tier 1 锁定已目视核查的核心参考文献具体 Panel → Tier 2 锁定**单一** SFL 目录 `template_id` 并实看预览图与描述/代码），登记至课题 `SUITE_VISUAL_ANCHOR_REGISTRY.tsv` 并共用单一辅助绘图函数；禁止盲目拼合多张旧草稿或凭模型主观臆断凑视觉风格。
- **画图前 `plotdata` 防呆与成套两轮审校**：新绘或修改前先确认无嵌套人群同轴混排、CI 与 `P` 同源一致、森林图采用单主估计值（禁未校正/校正双口径同图叠加）、队列/模型名规范、前后端干净分离、跨库模块无撞名、跨阶段主线一致且源表可重建；进入成套图件顶刊对标审计或 Cell 7 维精修时，按 [`plotdata` 准备与双轮顶刊审校规范](references/plotdata-and-visual-audit.md) 执行两轮审校与分层落地。

### 第二步：画布与图例硬规则

- **文字与语言（默认无主标题，禁加粗/汇报句式）**：图内文字全部用简洁规范的 CNS 学术英语，按 [主标题与图面展示文字顶刊词表](references/display-text-lexicon.md) 显式映射后端字段。**正式废除「每图保留一行加粗主标题」旧规**：坐标轴、分面条或图例已自明时一律省略主标题（`title = NULL`）；仅多子图同轴消歧时保留 1–3 词常规字重纯名词对象短标（禁加粗、禁 `Comparison of`/`Top 10`/`vs`/`n =` 等汇报句式，相对绘图区居中）。
- **区分图内 `plot legend` 与图外 `figure legend / caption`**：图内的色条、点径和分类键只保留简短英文指标名（如 `Average expression`、`Percent expressed`、`Proportion (%)`）。禁止把 `HALLMARK_*`/`GOBP_*`/`KEGG_*` 原始库前缀、后端 `snake_case` 字段、代码筛选串、内部阶段缩写（如 `KO + Day3 expr + regulon`、`Stage2 tissue source`、`Mean logCP10K`、`Detected (%)`）、`Fraction (%)` 单位冲突、误差棒或排序说明塞进坐标轴或图内图例；统计定义、样本量、检验方法与作者年份一律留在图外 `figure legend / caption`。
- **禁止自定义指标、小图案与画布底注**：禁止自造无文献背书的复合指标、装饰小图标/统计摘要盒、画布底注（`Target pool:`、阈值漏斗、分位数截断或后端状态文字）；不把质控计数拆成额外散点形状，也不用 `jet` / `rainbow` 表达连续数值。
- **固定配色与独立导出**：同一课题共用的分类颜色通过具名映射持续复用，不随子集筛选重新抽色；默认逐 panel 独立导出可编辑矢量 PDF（R 用 `cairo_pdf` 或 `svglite` 且禁用 `showtext`，Matplotlib 设 `pdf.fonttype = 42`）和同 layout 的 300 dpi PNG。
- **物理线宽、字体上下标与标题克制**：R `CairoPDF` 统一用 `lw_pt <- function(pt) pt / ggplot2::.pt` 与 `stroke_pt <- function(pt) 1.506 * lw_pt(pt)`；Linux 需真嵌入 `Arial-BoldItalicMT` 而切换 `grDevices::cairo_pdf` 时，局部按 `0.75×` 描边差异校准（`lw_gc(pt) = (pt / 0.75) / ggplot2::.pt`、`stroke_gc(pt) = 1.506 * lw_gc(pt)`），均以 PyMuPDF 实测 `[0.50, 1.50] pt` 为准。人类基因斜体，蛋白/调控子用正体单串 `TF(+)`（`parse = FALSE`）；Linux 纯 `Arial` 上下标改用 `paste()` 纯 Unicode `plotmath`（禁用 `%*%`/`~` 避免嵌入 `SymbolMT`），父字号 `≥ 10.0 pt`；轴标/分面条自明时默认省略主标题（`OMIT`），确需标题 `≤ 33` 字符且不含 `(n = ...)` 或 `vs`。
- **双轴一致性硬规（5 类常驻图型家族）**：每个常驻图型家族按「横向对标文献原图 + 纵向锁定唯一真实原型（`SUITE_VISUAL_ANCHOR_REGISTRY.tsv` + 单一辅助绘图函数）」统一成套图件，禁止拼合旧草稿或主观改款，多轮批量重构前建立 `PRE_*_HASH_LOCK.json` 保护未受影响面板（细则见 [`plotdata` 准备与双轮顶刊审校规范](references/plotdata-and-visual-audit.md) §2.1 与 [科研视觉规范与交付自查](references/cell-figure-guidelines.md) §2.2）：① **森林图**：单主估计值 + 95% CI + `P`（禁未校正与校正双口径同图叠加），统一 `est (low, high)`、`k`/`n` 分列、粗斜 `P`、底部单行图例；② **富集与方向排序**：自明时 `title = NULL`（禁轴标写 `Top N` 筛选计数），单量化指标排序仅高亮第 1 名（`#1`），色彩已编码显著性时不挂冗余 `FDR`/`P` 文字列，右侧图例统一字号与 `Size → Colorbar` 顺序，统一 `Percent expressed`；③ **表达点图**：全课题锁死单一 z-score 发散色阶 + 单一非负顺序色阶，连续顺序色阶按语义分离（未标准化 `Average expression` 与 `−log₁₀(FDR)` 显著性暖色阶区分），基因全斜体；④ **热图**：同一相关性/效应指标跨图共用同一发散色阶（可比面板锁相同上下限），格内文字动态 WCAG 对比度 `>= 4.5:1`；⑤ **组间分布图**：同图内并排子图与跨图同层级统一 `geom`（临床患者级全 Boxplot + 散点，单细胞级全 Violin + 内框，禁混画，仅极稀疏 `n < 5` 层降级为单点+中位横线）。

### 第三步：运行确定性检查与去白边

对候选脚本与 PDF 运行静态检查：

```bash
python -m plotagent.figure_lint --profile journal_final CANDIDATE.pdf SCRIPT.R
```

- **Tier-1 阻断项（必须修掉才能交付）**：包括矢量文字层缺失（`text_layer_present`、`code_no_showtext`、`code_pdf_fonttype42`）、画布中文、文字彼此重叠或压到矢量线条（`text_overlap`、`text_vector_line_collision`）、文字或墨迹碰边裁切、非规范 `plot legend` / 轴文案、汇报式主标题（`no_report_style_main_title` / `code_no_report_style_main_title`）、未校正与校正双口径森林图叠加（`no_defensive_dual_raw_adjusted_forest` / `code_no_defensive_dual_raw_adjusted_forest`）、画布底注、字号越界、非无衬线字体及外围白边超标（`no_excessive_whitespace`：单边白边 > 10% 或总外框空白 > 22%）。批检脚本须兼容 `BLOCK` 退出码 `1` 及 JSON 顶层为单元素 `list`。
- **无损裁白边与重检**：若四周空白超标，先收紧绘图脚本外边距，再执行 `python -m plotagent.trim_whitespace CANDIDATE.pdf --sync-png`（保留矢量文字层和 4 pt 均匀留白；无主标题分面图配 `--pad-pt 6.0`）并重跑 `figure_lint`。
- **Tier-2 几何提醒**：同行标签净距过小、纵向压叠或长文本提示等，结合实际画面调整换行与留白。

### 第四步：打开真图核对与交付收口

- 打开导出的 PDF 与 PNG 做**双轴真图核对**（横向对照参考论文原图 + 纵向并排对照本课题已锁定同图型面板）：自动化 `ALLOW` **不会拦截**分面 `NA` 塌陷、自由分面 `drop = FALSE` 复制标签、`ggrepel` 引线穿首字母、窄分面条裁字、框内文字贴边或跨图同图型漂移，必须真图肉眼复检（详见 [科研视觉规范与交付自查](references/cell-figure-guidelines.md) §3.1），并确认零残留 `Rplots.pdf`；宿主不具备看图能力时如实说明视觉核验未完成。
- 禁止为让检查通过而偷偷缩小字号、裁剪掉有效标签或修改分析数值。
- 交付时简洁列出修改点、保持不变的科学事实、输出文件路径、实际检查结果和任何未验证项。
