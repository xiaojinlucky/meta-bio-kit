# `plotdata` 准备与科研数据可视化双轮顶刊审校规范

本规范面向所有科研数据图（不限癌种、病种、组学模态或绘图库），补充 `cell-figure-guidelines.md` 与 `content-layout-and-guides.md` 中未覆盖的**画图前 `plotdata` 结构口径审计**、**Cell 级 7 维视觉精修提示词**、**`CairoPDF` 物理线宽与纯 `Arial` 上下标铁律**、**顶部标题三级裁决**及**跨家族双模型真盲审工程契约**。

---

## 1. 核心尺度：上游统计反过度防御，但 `plotdata` 与可视化零妥协

1. **两个审查阶段严格分治**：
   - **上游数据分析 / 统计方法**：遵循领域主流常规（如单细胞分析以细胞级检验为主口径），不搞吹毛求疵的统计学过度防御，不强行用小样本降级检验替换主分析或塞进主图自我拆台。
   - **下游 `plotdata` 准备与数据可视化本身**：**零妥协**。必须逐图、逐行、逐列文字、文字背后的数据口径以及 `Figure Legend` 逐项调研并追问：「**高质量期刊会这样做吗？会怎么写、怎么处理？**」
2. **实证基准（聚焦可视化，渐进检索防膨胀，禁止凭模型印象盲审）**：
   - 审校或改字前必须按 [真实文献对标与防空中楼阁协议](real-paper-benchmarks.md) 先查目录索引过滤出 **Top 3–5 篇**同图型原图或实测色板，再按需阅读或渲染目标页（严禁整库读入上下文），覆盖 3 类可视化参考桶（① 同图型顶刊原图与 `plotdata` 范式〔含注释图展示规范〕；② 团队已发表目标期刊视觉尺度与图注范式；③ 实测论文色板库 / SFL 原型）。上游细胞注释算法与分析/MVP 路线规划归上游规划与主线技能负责。
   - **出版 PDF 栅格陷阱**：多数顶刊 PDF 正文图件为内嵌栅格，纯文本抽取常读不到图面标签；须用 `pymupdf` 渲染目标页为 `160–180 dpi` PNG 目视核对并标注 `[Journal Year, DOI, Fig. X Panel Y]` 出处。无法取得或未目视真实原页时必须显式标注 **`UNBENCHMARKED_PROVISIONAL`**。
   - 发起独立或外部审校指令时，**必须显式写清**目标图件/源表/脚本路径、参考顶刊文献路径以及「禁止滑向统计学过度防御」的边界。

---

## 2. 第一轮审查：画图前 `plotdata` 准备与顶刊结构口径审计（7 类必查硬伤与正误对照）

在调整字号、线宽和配色之前，先审数据和呈现结构本身，重点拦截以下 7 类顶刊通常不会出现的硬伤：

| 类别 | 常见翻车模式（错例） | 顶刊规范修法（正例） |
|---|---|---|
| **1. 嵌套 / 重叠人群混轴** | 热图/点阵同轴并列 `All cells`、`GroupA cells`、`Subcluster01`、`GroupA Subcluster01`；或漏斗图把“记录数”与“唯一对象数”画成等单位条形 | 主图锁死单一互斥层（必要时单列供体级一致性行）；母群与亚群物理拆图/分面；分母层级在图注显式交代 |
| **2. 森林图与统计口径混拼** | 同行画参数 `95% CI`（跨 0），却填非参数 `Wilcoxon P < 0.05` 并标显著加粗；同一森林图画布并列叠加未校正（`Raw r/ρ`、`Unadjusted/Crude OR/HR`）与校正（`Partial r/ρ`、`Adjusted OR/HR`）双点或双数值列；同列混用 `n`（患者数）与 `k`（研究数）；病理实测与转录组代理混装 `Control` 列；协变量不同的多因素模型拼进同一表 | 同行点估计、95% CI 与 `P` 值强制同源同一统计口径；`P ≥ 0.05` 行退灰 `#8C9BA5`，仅加粗组头与汇总行；**单主估计值反过度防御森林图规范**：同一森林图每行只展示锁定的单一主效应量 + 95% CI + `P`，严禁在同一画布并列叠加未校正（`Raw r/ρ`、`Unadjusted/Crude OR/HR`）与校正（`Partial r/ρ`、`Adjusted OR/HR`）双点或双数值列（未校正基线留存上游总览图、`*_source.tsv`〔标 `in_plot = FALSE`〕或图外 Figure Legend）；统一 `est (low, high)`、`k` 与 `n` 分列、粗斜 `P`；病理实测独立置底栏；不同协变量模型拆表标明参照组与步长；底部单行图例含汇总菱形键 |
| **3. 评分/验证集/模型标签漂移与高亮越界** | 热图用 `ssGSEA`、森林图未调整值用 `z-mean` 致队列相关性翻号；多模型榜单把训练集 `in-sample` AUC 与外部验证 AUC 等权平均排序，或给非 `#1` 的普通候选组合也加高亮框；仅含单基因+治疗方案却标为 `Clinical model`；擅自杜撰未核实正式试验名 | 跨图锁死同一评分法并校验 `max_abs_diff == 0`；用 `column_split` 物理隔离 `Training` 与 `External validation` 并增设独立外部均值排名列；**单量化指标排序基准图仅高亮绝对指标第 1 名（`#1`）**，其余并列候选退为中性基线；模型名如实反映入模特征；未核实正式试验名时保留规范数据库编号 |
| **4. 小提琴/偏态分布失真与同图混画** | 小提琴静默剔除零表达细胞，纵轴却标无限定词全表达且贴全细胞 `P`；同一张图内并排展示同含义子图时左边画小提琴、右边画箱线图；对零膨胀偏态单细胞数据画 `Mean ± SEM` 柱状图（dynamite plot） | 阳性子集小提琴/箱图据实标明阳性细胞表达并对齐子集 `P`；**同图内并排子图与跨图同层级统一 `geom`**（临床患者级全 Boxplot + 散点，单细胞级全 Violin + 内嵌箱框；仅 `n < 5` 极稀疏层降级单点+中位横线）；禁用 dynamite plot |
| **5. 前后端未分离 / 软件名占轴** | 轴标或标题写 `CellChat pathway`、`CopyKAT calls (%)`、`Cleaned`、`Official`、`Pooled`、`External`、`Block 1–3`、`Node`、`in-sample`、`preselector`、`QC`；在亚群编号括号内夹带自定义功能标注 | 轴标用纯生物学量（`ECM signaling pathway`、`Inferred ploidy (%)`），软件/算法名移入图注；亚群用纯净编号（如 `Epi01–05`、`Fib01–03`），有充分证据时再另行规范命名 |
| **6. 双量纲共用色条 / 模块撞名** | `Cliff's δ` 与 `Spearman's ρ` 共用同一根色条；跨队列/跨模态 WGCNA 保留软件默认颜色名导致两个同名 `Blue`/`Brown` 富集方向完全相反 | 异类效应量拆双独立竖排色条；跨模态模块统一建立持久化共享映射表（如 `BM1–BMn` / `EM1–EMn`），跨图与图注全量替换防脚本各自硬编码 |
| **7. 源表不可重建、四态混淆与脱敏漏网** | 随图 TSV 仅存 8 行汇总却画小提琴；笛卡尔积补零掩盖缺失；对外 Source Data 暴露真实供体前缀条形码，或匿名格式混用 `G1_1`/`G1-P1`，正则提取致 `donor_id` 留空 | 导出脱敏可重建长表（网络图附边表）+ 显式 `status` 列（`observed / threshold_filtered / missing / not_assessed`）；源头统一连字符匿名格式（如 `G1-P1`）并强制 `stopifnot(!anyNA(donor_id))`；对外脱敏包与内部真实 ID 复现包严格隔离 |

**附加硬核查（成套图必查）**：
- **跨阶段叙事一致性与分母桥接**：多阶段合并成稿前，逐张检查旧图是否仍残留已废弃靶点/假说（防前后矛盾）；同类上游参数（如细胞通讯 `population.size`）前后锁定一致；同谱系多阶段分母差异须在整合图注显式交代过滤映射。
- **外部审稿报告数字交叉核验**：落地任何模型审计报告前，**必须回查手稿与 `*_source.tsv` 实测真源**核对各队列样本量 `n`、分组人数与效应值，严禁抄用审稿模型笔误。
- **单 panel 独立交付**：严禁自主多图拼版，遵循「核心文献原图 → SFL 图鉴 / 主分析包原生 → PlotAgent 规范」梯队，逐 panel 导出单页矢量 PDF + 300 dpi PNG + 源表 TSV + 英文图注。

### 2.1 双轴一致性硬规与原型锚定纵向统一流程

成套论文图件不仅要**横向**对标真实已发表文献原图，还必须**纵向**统一同一课题内全部同图型面板（严禁盲目拼合多张旧草稿或凭模型主观臆断拼凑视觉风格）：

- **原型锚定纵向统一流程（每个常驻图型家族执行一次）**：
  1. **Tier 1 优先**：锁定核心参考文献中**已目视核查**的具体 Panel 作为唯一原型（记录 `[Journal Year, DOI, Fig. X Panel Y]`）；
  2. **Tier 2 替代**：无法 1:1 复刻时，锁定**单一** SFL 目录 `template_id`（必须实看预览图与描述/代码后拍板，禁同家族混用多张模板）；
  3. **登记、哈希锁与复用**：将 `chart_family`、`canonical_anchor_id`、`template_id`（或 `reference_code`）与配色/字体参数登记至课题 **`SUITE_VISUAL_ANCHOR_REGISTRY.tsv`**，同一家族全部面板共用**单一辅助绘图函数**；批量重构前建立 **`PRE_*_HASH_LOCK.json`** 保护未受影响面板；
  4. **连续顺序色阶按语义分离与可比上下限**：例如未标准化 `Average expression` 非负顺序色阶必须与 `−log₁₀(FDR)` 显著性暖黄橙红顺序色阶严格区分，不得混用；同一相关性/效应量指标跨图共用统一色阶与可比上下限（如相关系数热图统一 `[-0.8, 0.8]`）。

| 常驻图型家族 | 纵向统一硬规（同课题全部同图型面板共享） |
|---|---|
| **① 森林图** | 单主估计值 + 95% CI + `P`（严禁在同一画布并列叠加未校正 `Raw r/ρ`/`Unadjusted`/`Crude OR/HR` 与校正 `Partial r/ρ`/`Adjusted OR/HR`）；统一 `est (low, high)`（圆括号逗号 + 真负号 `−`）；`k` 与 `n` 分列右对齐；粗斜体 `P`；底部单行图例（含汇总菱形键）。 |
| **② 富集与方向排序** | 轴标/分面自明时 `title = NULL`（禁轴标写 `Top N` 筛选计数）；单量化指标排序基准图仅高亮 `#1`；色彩已编码显著性（如 `BH FDR < 0.05`）时不挂冗余 `FDR`/`P` 文字列；右侧竖排图例统一字号与 `Size → Colorbar` 顺序；统一表达比例词表 `Percent expressed`。 |
| **③ 表达点图** | 全课题锁死单一 z-score 发散色阶（中心 `0`）+ 单一非负顺序色阶，不随脚本私改色板；连续顺序色阶按语义分离（如未标准化 `Average expression` 顺序色阶与 `−log₁₀(FDR)` 显著性暖色阶区分）；基因名全斜体（`Arial-ItalicMT`）；点径标尺用透明空心黑框圆并统一 `Percent expressed` 与 `Size → Colorbar` 顺序。 |
| **④ 热图** | 同一相关性/效应指标跨图共用同一发散色阶与可比上下限（异量纲指标拆独立色阶与独立竖排色条）；格内印刷文字动态按 WCAG 相对亮度选黑白字，保证对比度 `>= 4.5:1`（相对亮度阈值约 `0.18`，非硬编码 `0.36`）。 |
| **⑤ 组间分布图** | 同图内并排子图与跨图同层级统一 `geom`：临床患者级全用 Boxplot + 散点，单细胞级全用 Violin + 内嵌箱框，同图同层级严禁混画；仅 `n < 5` 极稀疏层降级为单点 + 中位横线。 |

---

## 3. 第二轮审查：Cell 正刊 7 维视觉精修与底层渲染铁律

### 3.1 通用可复用的 7 维审校提示词框架

启动独立审稿模型时，附带目标 PDF/PNG/源表路径、参考顶刊原页快照与以下标准指令：

> 以 Cell 正刊审稿人的身份，**先对照真实已发表的高水平同类论文原图（禁止凭印象猜测；若当前环境无法查看原图，必须显式标注 `UNBENCHMARKED_PROVISIONAL`）**，逐张审查图片的可视化与数据格式化效果：
> 1. **线条粗细**（物理 `pt` 实测，核对坐标轴、刻度、数据线、误差棒与描边）
> 2. **内容排版**（留白密度、分面间距、表格内嵌森林图紧凑度、复合图部件对齐）
> 3. **标题、坐标轴、图内图例（`plot legend`：色条/点径/分类键）文字的表述**（按 `display-text-lexicon.md` 核对规范 CNS 学术英语：无“草台班子”汇报句式主标题、无加粗主标题、无 `HALLMARK_*`/后端 `snake_case`/内部缩写/脚本拼接串/自定义指标或小图案，非必要省略冗余顶部大标题；严格区分图内 `plot legend` 与图外 `figure legend / caption`，严禁混称）
> 4. **字号大小**（按最终物理尺寸读回核对，100% 纯 `Arial`）
> 5. **图内图例（`plot legend`）的位置、单行紧凑度与对齐**（底部默认单行、多变量拆分、无碰撞）
> 6. **配色**（跨图身份色一致、亚群与大谱系不撞色、不显著项克制退灰）
> 7. **生物学信息密度**（有效信息占比、去重复与装饰元素、去画布底部方法注脚）
>
> 结合 PlotAgent 规则（如「图片要不要添加标题、添加什么样的标题」）给出可执行修改建议。严禁滑向统计学过度防御。

### 3.2 已验证工程落标（字体、纯 `Arial` 上下标、物理线宽与拆 Span 清 `label_gap`）

- **基因斜体 vs 蛋白/调控子正体定案**：
  - **人类基因符号**使用斜体（`*GeneA*`）；
  - **转录因子蛋白 / 调控子活性标记**统一使用**正体无空格单字符串 `"TF1(+)"`（`parse = FALSE`）**，严禁写成 `italic('TF1')*' (+)'`（既违背顶刊调控子排版惯例，又会拆 Span 引爆 `label_gap` 并与图例空格冲突）。
- **Linux `CairoPDF` 纯 `Arial` 上下标实测铁律（必守）**：
  - **错例 1**：直接写 Unicode 上下标 `10⁻⁵` / `log₂` → 系统 `Arial` 缺字形，静默回退 `DejaVuSans`。
  - **错例 2**：写含 `%*%` 或 `~` 的 `plotmath`（如 `'P = 2.7' %*% 10^-5` 或 `log[2] ~ "fold change"`）→ **实测强制嵌入 `SymbolMT` 且提取文本乱码**，破坏纯 `Arial` 门禁。
  - **正例**：统一改用 **`paste()` 纯 Unicode `plotmath`**（禁用 `%*%` 与 `~`，乘号用 `\u00d7` `×`、负号用 `\u2212` `−`）：
    ```r
    # 100% 纯 ArialMT、零 SymbolMT、零 label_gap：
    'paste("P = 2.7 \u00d7 10"^"\u22125")'
    'paste("log"["2"], " fold change")'
    ```
  - **父字号硬底线**：含上下标的 `plotmath` 轴标/图例/标注，父字号须设 **`≥ 10.0–10.4 pt`**（否则上下标缩至 `6.8–6.9 pt` 触发 `min_font_size < 7.0 pt` 阻断）；若用 `ggtext` HTML 上标，须显式写 `<sup style='font-size:8.0pt'>` 并排查同行 `label_gap`。
- **根治 `ggtext` / 混排拆 Span 引爆的 Tier-2 `label_gap` 与 `row_collision`（4 招）**：
  1. 调控子改单串正体 `parse = FALSE`；
  2. 散点相关性 `r` 与 `P` 拆成上下两行 `plotmath` 并拉足行距；
  3. 配受体对长轴标签改为整串纯文本（如 `FN1 -> (ITGAV + ITGB1)` 渲染为纯字符）；
  4. 缩减过密点径图例档位（7 档 → 3–4 档），消除垂直 `row_collision`。
- **物理线宽统一（PyMuPDF 实测裁决）**：
  - **绝不凭代码公式推算代替导出 PDF 的 PyMuPDF 实测描边宽度**；
  - R 公共样式默认（`Cairo::CairoPDF`）统一 `lw_pt <- function(pt) pt / ggplot2::.pt` 与 `stroke_pt <- function(pt) 1.506 * lw_pt(pt)`；切换后清除旧版裸写 `stroke = 0.65`（实测达 `1.23 pt`）及盲目乘/除 `0.75` 的覆写，并将 `< 0.50` 的线宽及空心圆描边提至 `≥ 0.50 pt`；
  - **Linux `grDevices::cairo_pdf` 真嵌入 `Arial-BoldItalicMT` 校准经验**：当森林图粗斜 `P` 或斜体表头在 Linux 上必须真嵌入 `Arial-BoldItalicMT` 而从 `Cairo::CairoPDF` 切至 `grDevices::cairo_pdf` 时，后者会按 `0.75×` 缩放描边，须在局部脚本定义校准函数 `lw_gc <- function(pt) (pt / 0.75) / ggplot2::.pt` 与 `stroke_gc <- function(pt) 1.506 * lw_gc(pt)`（勿改动共享 `CairoPDF` 样式表），再以 PyMuPDF 实测全部可见描边确认落在 **`[0.50, 1.50] pt`**。
- **符号、分面条与图例基线**：
  - 100% 纯 `Arial` 嵌入；`vs` → `versus`、ASCII `-` → 真负号 `−`、去掉数值前导 `+` 号；
  - 分面条全局统一极淡灰底 `#F4F5F7` + `#475569` `0.5 pt` 细框（上下对齐双排图仅首排保留防重复）；
  - 亚群专属色板与大谱系色值隔离不撞色；三态符号（显著实点 / 未显著空圈 / 未评估灰短横）图例补齐；统计方法、双层样本量与误差定义收归图外 `Figure Legend`（见 `content-layout-and-guides.md` §4.2）。

### 3.3 顶部标题三级裁决、`check_panel()` 校验与删标题后级联检查

- 正式废除“每图强制保留一行加粗主标题”旧规（见 [主标题与图面展示文字顶刊词表](display-text-lexicon.md) §1），逐图执行三级判定：
  - `OMIT`：轴标、分面条或图例已自明时默认省略主标题（`title = NULL`）；
  - `KEEP_SHORT`：仅多图同轴消歧时保留 1–3 词**常规字重**纯名词对象短标（禁加粗）；
  - `REWRITE`：确需标题时改写为 **`≤ 33` 字符**的纯对象/队列短语，**无汇报句式（`Comparison of` / `Top 10` 等）、无 `(n = ...)`、无 `vs`**。
- 公共检查函数 `check_panel()` 必须放行 `title = NULL`；非空标题校验：单行、无子图号（`A.`/`Figure 1`）、无 `(n = ...)` / `vs`、单行渲染宽 **`≤ 0.48 * width_mm`**。
- **同步清理局部封装函数**：若各脚本内另写有 `emit_*()` 包装函数，须同步移除其中重复的“强制主标题非空”旧断言。
- **删标题后级联复查**：① 全画布是否丢失研究对象主语（丢失则改为 `REWRITE` 短题，而非盲目 `OMIT`）；② 轴标题长度控制在 `≤ 40` 字符且不超画布宽 `50%`。

---

## 4. 双模型真盲审编排与分层闭环验收

1. **跨家族双模型真盲态并发审查**：并发启动 2 个不同模型家族的独立审查者，在只读隔离、互不可见条件下分别输出评审报告 MD 与逐 panel 台账 TSV。
2. **高 ROI 分层改造**：**Tier A**（源表脱敏合规 → 共识 `P0` `plotdata` 重构与拆轴 → 跨期主线与模块编号一致性）→ **Tier B**（公共样式、物理线宽、标题三级裁决、色板、图例与学术英语批量统一）→ **Tier C**（规范 `Figure Legend` 收口与图面数值逐项校准）。
3. **闭环验收门禁**：全量 `python -m plotagent.figure_lint --profile journal_final`（Tier-1 100% `ALLOW`，Tier-2 清零或逐项核查无遮挡）+ PyMuPDF 遥测（纯 `Arial`、线宽、字号、空白率）+ 重点/高改动 PNG 肉眼读回 + 同步刷新审阅工作台 HTML 与整合图注（核验 Base64 SHA-256 一致）。

---

## 5. 可直接复用的双轮盲审任务书工程契约

1. **审前双实证底座前置**：
   - 批跑导出全量现役 PDF 遥测表（14 列：`Panel_ID | Width_mm | Height_mm | Blank_Area_Pct | Margins_L_R_T_B | Placed_Font_Sizes_pt | Fonts | Rotated_Spans | Top_Text_Line | Top_Text_Chars | Top_Text_Width_Ratio | Tier1_Gate | Tier2_Failed_Rules | Tier2_Details`）；
   - 将真实顶刊参考原页渲染为 160–180 dpi PNG 快照配索引表（`REF_SNAPSHOT_INDEX.tsv`），强制审稿者**直接目视看图对标**而非凭文本记忆猜测。
2. **显式清单与排除项**：明确列出全部待审现役面板精确路径，并**显式点名排除同目录历史残留/已修剪旧图**，防台账污染。
3. **6 条防越界/防漂移红线**：① 严格只读保护（锁定唯一允许输出目录，仅留 MD + TSV 两文件，零残留辅助脚本）；② 严禁滑向统计学过度防御（禁挑样本量、禁索湿实验/新队列、禁质疑上游主流方法、禁画布底部塞免责注脚）；③ 真盲态隔离（禁读/提对端目录与模型）；④ 零 PII 脱敏约束；⑤ 禁杜撰试验名/样本数/文献页码；⑥ 落地前必须回查源表与 PDF 遥测交叉裁决（不盲信单家模型数字或代码推算）。
4. **标准化闭集枚举 TSV 台账 Schema**：
   - **Round 1（10 列）**：`Phase | Figure_Group | Panel_ID | Severity | Issue_Category | Current_Plotdata_Or_Visual_Problem | Current_InFigure_Text | TopJournal_Standard_And_Benchmark | Actionable_Plotdata_And_Visual_Fix | Proposed_InFigure_Text_And_Legend`；枚举：`Severity ∈ {P0_Plotdata_Rebuild, P1_Label_And_Visual_Polish, P2_Minor_Consistency, PASS_Keep_As_Is}`，`Issue_Category ∈ {Nested_Population_Mixing, Backend_Jargon_Or_Meta_Label, Mixed_Caliber_Forest_Or_Cohort, Chart_Type_Or_Encoding, Visual_Hierarchy_Or_Style_Consistency, Figure_Legend_Standard, None}`。
   - **Round 2（12 列）**：`Phase | Figure_Group | Panel_ID | Priority | Title_Action | Proposed_Title | Stroke_Fix | Layout_And_Density_Fix | Axis_And_Legend_Text_Fix | Font_Size_Fix | Legend_Position_Fix | Color_Fix_And_Benchmark_Basis`；枚举：`Priority ∈ {P0_Must_Fix, P1_High_ROI_Polish, P2_Optional_Tweak, PASS_Publication_Ready}`，`Title_Action ∈ {OMIT, KEEP_SHORT, REWRITE}`（`OMIT` 时 `Proposed_Title = NONE`）。
5. **审后 6 项自动化验收**：启动前记录受保护文件哈希快照，审后校验 ① 外部修改数 = 0；② UTF-8 无 BOM + 行数/列数/闭集枚举 0 错；③ 现役 100% 覆盖且 0 已修剪旧图混入；④ 盲态零对端引用；⑤ 防御性术语 = 0 且顶刊实测引用核实；⑥ 零 PII 泄露。
6. **批量改造安全护栏与防御断言**：改前全量备份；分波次改图对前序已验收面板加 SHA-256 哈希锁；所有分面因子构造后强制 `stopifnot(!anyNA(facet_col))`；批跑后核查零残留 `Rplots.pdf` 并按 `cell-figure-guidelines.md` §3.1 逐项肉眼复检 5 类静默视觉杀手。
