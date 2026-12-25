# 顶刊画图标准与 7 项审图清单（阶段 3）

上级入口：[SKILL.md](../SKILL.md#阶段-3把确认好的节点精修成发表级正式图)。这一阶段把已经确认过逻辑的图，按 CNS 正刊和主要子刊的视觉习惯精修成发表级单图。

## 1. 画布干干净净：前后端彻底分离

画布是给读者和审稿人看的，后台的数据筛选、质控分支和调试笔记全部留在代码、源表、图注或网页折叠区里，绝不混到图面上：

- **不自造指标，也不把不同层级混进同一张图**：
  - 所有指标必须来自顶刊通用做法或分析包原生输出，不能自己编综合评分或内部缩写轴标（如 `XX gain`）。
  - 不同生物学层级（一级细胞大类 vs 二级亚类）、不同统计单位（样本级 vs 细胞级）、不同实体品类（细胞比例 vs 单基因 vs 基因程序 vs 转录因子活性 vs 通讯强度）或不同量纲（表达量 vs 阳性率、各自除以最大值强压 `0–1` 同轴），必须拆成独立单图，在审阅页里按因果先后串联。
- **不在图面加自创分级、怪符号或图底方法注脚**：
  - 不在画布上放后台分级条（如 `Tier A / Tier B / Tier C`）或非通用符号（如十字架 `†`）；显著性只用标准星号（`*` / `**` / `***`）或简洁 `P` 值。
  - 严禁在图底部或边角写方法注脚、筛选漏斗、阈值或截断说明（如 `Target pool: ...`、`Not in prior: ...`、`score >= 0.5`、`clipped to 0.5–99.5%`、`ranked by ...`、`Bottom n values are ...`、`158 up -> 21 -> 4`、`* Contact-dependent`）。
- **逐 Panel 必过硬门禁：严格区分图内图例（`plot legend`）和图外图注（`figure legend / caption`）**：
  - `plot legend` 指画布里面的色条、点大小标尺和分类键；`figure legend / caption` 指图外面的说明段落。两者绝不混称。
  - 每张 Panel 的坐标轴、分面条、细胞名、分组名和 `plot legend`，只写简短规范的 CNS 英文（如 `Average expression`、`Percent expressed`、`Percentage`、`Proportion (%)`、`GeneActivity (Z-score)`）。**源码和 PDF 双端硬拦截**（`no_nonstandard_plot_legend_or_axis_text` / `code_no_nonstandard_plot_legend_or_axis_text`）以下错误：脚本拼接串（`KO + expr + regulon`、`KO + expr only`）、内部阶段/后台词（`Stage 2 tissue source`、`Mean logCP10K`、`Detected (%)`、`QC_`、`raw_v2`、`post_basic`、`in-sample`）、`Fraction ... (%)` 单位冲突、把误差棒/置信区间/排序规则/作者年份/样本比例括号写进轴或图例（`mean +/- SE`、`95% CI`、`ordered by`、`in Smith 2025`、`(3/3)`），以及剧透括号（`(S2 peak)`）。
  - 轴标或条目本身已经清楚时，省去多余的顶部大标题和图例标题；误差棒、排序规则、样本量和必要局限全部写进图外 `figure legend`。同时不硬塞无关的“应激对照行”、`Not evaluated` 灰格或组内稀疏样本空心点。
- **单主估计值森林图与原型锚定纵向统一（双轴对齐）**：
  - 每个常驻图型家族先锁**唯一真实原型**（Tier 1 已目视核查的核心参考文献具体 Panel → Tier 2 **单一**已实看预览图与描述/代码的 SFL `template_id`），登记至课题 `SUITE_VISUAL_ANCHOR_REGISTRY.tsv` 并共用单一辅助绘图函数；严禁盲目拼合多张旧草稿或凭模型主观臆断拼凑视觉风格；
  - 5 类常驻图型家族：① **森林图**仅展示单一锁定主估计值 + 95% CI + `P`，严禁在同一画布并列叠加未校正（`Raw r/ρ`、`Unadjusted/Crude OR/HR`）与校正（`Partial r/ρ`、`Adjusted OR/HR`）双点或双数值列（未校正基线留存上游总览图、`*_source.tsv` 或图外 `figure legend`），统一 `est (low, high)`、`k`/`n` 分列、粗斜 `P`、底部单行图例；② **富集与方向排序**自明时 `title = NULL`（禁轴标写 `Top N` 筛选计数）、单量化指标排序基准图仅高亮 `#1`（`single_metric_top1_highlight`）、色彩已编码显著性时不挂冗余 `FDR`/`P` 文字列、右侧图例统一字号与 `Size → Colorbar` 顺序、统一 `Percent expressed`；③ **表达点图**全课题锁死单一 z-score 发散色阶 + 单一非负顺序色阶（未标准化 `Average expression` 与 `−log₁₀(FDR)` 显著性暖色阶区分），基因全斜体；④ **热图**同一相关性/效应指标跨图共用同一发散色阶与可比上下限，格内文字动态 WCAG 对比度 `>= 4.5:1`；⑤ **组间分布图**同图内并排子图与跨图同层级统一 `geom`（`intra_panel_geom_consistency`：临床患者级全 Boxplot + 散点，单细胞级全 Violin + 内框，禁左小提琴右箱线混画，仅 `n < 5` 极稀疏层降级单点+中位横线）。
- **一张图只画一个独立 Panel**：图内不加 A/B/C 分图号，也不在绘图脚本里硬拼多张图（同一指标共用坐标轴的分面除外，分面条只写组名）。

## 2. 画图选型顺序（严禁退化成粗糙自画图）

每张正式图都按下面顺序选定画法，绝不跳过前两步直接自由发挥手搓粗糙图：

| 优先级 | 适用情况 | 怎么执行 |
| --- | --- | --- |
| **第 1 选择（首选）** | 核心参考论文对应 Panel 的数据结构、比较维度和分析包跟我们匹配 | **1:1 复刻核心参考论文对应 Panel**：对齐图型、坐标轴方向、刻度起点、显著性标注样式（原文直接写简洁 `P` 值就不画多余跨线括号，原文无图例就不硬加图例）和图例位置，优先调用对应生信分析包的原生画图函数。不擅自加三行摘要框或右侧冗余 `FDR` 文字列。 |
| **第 2 选择（有序替代）** | 受分组数、样本量或包版本限制，确实无法 1:1 复刻原图 | **两条成熟路径同等优先**：① 检索 **SFL 统一发表级图库**（查 `org.scientificfigurelibrary.local` 时禁传 `codeStatus: "provided"`），**先调用预览图与描述/代码核验**后锁定**单一** `template_id` 并登记至 `SUITE_VISUAL_ANCHOR_REGISTRY.tsv`（同家族共用单一辅助绘图函数）；② 直接调用主分析包自带的成体系画图函数（比如 R 里的 `SCOP`、Python 里的 `OmicVerse`）。没有本地图库时，从 CNS/主要子刊补选 1 张数据结构匹配的成熟原图参考。 |
| **第 3 选择（仅限非定量示意图）** | 机制模式图、实验流程图 | 不用统计代码硬画方框表格，改用科研生图工具或矢量软件做极简线条、纯白底、少渐变的干净示意图。 |

## 3. 画图前先用脚本核对层级和单位

正式写终图脚本前，先填一份最小 `plot_spec.json` 写明生物学层级、统计单位、汇总单位、指标来源和画法层级（推荐同时提供 `chart_family`、`canonical_anchor_id` 与已锁定同图型面板的 `suite_peers`，由 `suite_chart_family_consistency` 核验 `palette_id`、`ci_format`、`distribution_geom` 与 `title_policy` 纵向一致，并由 `suite_prototype_anchor_consistency` 拦住同图型混用不同原型锚点/SFL `template_id`），运行内置脚本提前拦下跨层级混画、同图内混用 `geom`（`intra_panel_geom_consistency`）、单指标排序高亮非 `#1`（`single_metric_top1_highlight`）、自造指标、主观或拼合旧草稿风格（`no_subjective_or_stitched_visual_style`）及双口径森林图叠画（`no_defensive_raw_adjusted_dual_estimate`）：

```text
python <技能目录>/scripts/check_plot_spec.py <plot_spec.json>
```

如果确实需要把不同层级（比如细胞比例 + 标记基因表达）并排放在一张图里对照，必须声明 `multi_track: true` 且每条轨道各自独立标尺和独立图例（`independent_scale: true`、`independent_legend: true`）。修改本技能规则或脚本后，运行 `python <技能目录>/scripts/run_regression_checks.py` 复测全部固定回归用例。

## 4. 出版级排版基线

| 要素 | 默认规范（项目或目标期刊另有要求时按项目走） |
| --- | --- |
| 字体与字号 | 英文图面默认无衬线字体 Arial（R 用 `cairo_pdf`/`svglite`，禁用 `showtext`；Python 设 `pdf.fonttype = 42`）；最终尺寸下普通刻度与 `plot legend` 从 7 pt 起步、轴标题 8 pt（允许范围 7–12 pt）；轴标或分面已自明时省略顶部主标题，保留时简短（建议 ≤ 40 字符）且相对绘图区居中 |
| 物理画布与导出 | 完整 Figure 栏宽参考单栏 85 mm、1.5 栏 114 mm、双栏 174 mm，单图按内容自然比例定宽高（不默认画正方形，也不先画超大画布再缩小）；同一排版导出矢量 PDF 和 300 dpi PNG |
| 线条与底板 | 纯白底板、无背景网格与阴影；轴线 0.75 pt、刻度 0.5 pt、数据线 1 pt、误差棒 0.8 pt |
| 图内图例与富集上限 | `plot legend` 保持简短规范 CNS 英文；底部单一分类图例默认单行紧凑排列，放在完整横轴文字之后留 2–6 pt 净距；不同变量（分类 / 连续色条 / 点大小）拆开排；富集通路超过 10 条时图上最多放前 10 条（全量留源表并标 `in_plot`），防止通路名意外折行 |
| 配色 | 层级化低至中饱和配色（冷色为主、克制暖色强调）；同一课题具名配色跨图锁死不变；连续量用感知均匀色带，发散量标清中心值，禁用 `jet`/`rainbow` |

## 5. 程序硬检与独立 7 项审图

每张正式 Panel 导出后依次走两步检查：

1. **程序自动质检**：运行内置轻量检查器（环境装有完整质检工具时优先调用）：

```text
python <技能目录>/scripts/lint_figure_pdf.py <候选.pdf> --code <绘图脚本>
```

只要出现 `BLOCK` 项（含逐 Panel 硬门禁 `no_nonstandard_plot_legend_or_axis_text` / `code_no_nonstandard_plot_legend_or_axis_text`、`no_defensive_dual_raw_adjusted_forest` / `code_no_defensive_dual_raw_adjusted_forest`、字号低于 7 pt、`showtext`、画布超宽、图底方法注脚 `no_canvas_method_footnote`、四周无效白边超标 `no_excessive_whitespace`（单边 > 10% 或外框空白面积 > 22%）），必须修好再交付。收紧脚本外边距后若仍有多余白边，运行 `lint_figure_pdf.py <候选.pdf> --trim --sync-png`（底层调用 `pdfCropMargins`）无损裁白边并同步重渲 300 dpi PNG，禁止靠缩字或删标签绕过检查。

2. **独立上下文 7 项审图**：打开我方成品 PNG 和参考论文原图（或 SFL 模板预览图），逐项核对：
   1. 线条粗细与描边是否符合规范；
   2. 排版、留白与多部件对齐是否自然；
   3. 标题、坐标轴和图内图例（`plot legend`）文字是否符合 CNS 学术英语，无脚本拼接/内部缩写或多余顶部大标题；
   4. 最终尺寸下字号是否清晰可读；
   5. 图内图例（`plot legend`）的位置、单行紧凑度、对齐和完整性；
   6. 配色语义、色觉区分度和跨图一致性；
   7. **指标与统计层级一致性**（不自造复合指标、不跨层级混画）、**叙事连贯性（禁事后剧透——下游才找到的对象不能在上游图提前标红；同批差异对比图主角方向统一、不上下倒挂）**，以及与参考图的契合度。

发现共性问题时，顺手把本批次所有同类图一并修好；复检通过后在 `workbench.json` 标为 `is_manuscript_fig: true` 和 `status: "locked"`。
