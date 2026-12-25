<p align="center">
  <img src="./assets/readme/hero.png" width="100%" alt="meta-bio-kit：做科研的Meta师兄单细胞与空间组学 AI 工具箱，包含 cherry-pick（定主线审图）、bio-code（拆计算画图）和 plot-agent（选图查 PDF）三个开源模块">
</p>

<p align="center">
  <strong>做科研的Meta师兄</strong> · 单细胞与空间组学 AI 实战工具箱（已开源 <code>cherry-pick</code>、<code>bio-code</code> 和 <code>plot-agent</code>）<br>
  <a href="#30-秒看懂怎么选">30 秒选型</a> ·
  <a href="#实拍效果与验证结果">实拍效果</a> ·
  <a href="#三大模块如何工作">三大模块</a> ·
  <a href="#安装与-5-分钟上手">快速上手</a> ·
  <a href="#仓库目录与-27-项自动检查">目录与 27 项自检</a> ·
  <a href="#常见问题与适用范围">常见问题</a>
</p>

---

## 30 秒看懂怎么选

我们在真实的单细胞与空间转录组课题里，把「找顶刊对标路线 → 写可改的科研脚本 → 检查导出图表并看图拍板」沉淀成了三个独立技能包（Skill），可以直接装进常用的 AI 编程助手里按需调用。

| 你当前遇到的问题 | 优先用哪个模块 | 核心交付结果 |
|---|---|---|
| 刚拿到数据集，不知道按哪篇顶刊顺序推进，也不想让 AI 一口气跑歪 | **[`cherry-pick`](./cherry-pick/)** | 对标文献的逻辑骨架清单 + 左图右文献离线双栏审图网页 |
| AI 把耗时计算和画图全混在一个长脚本里，每次调配色或改阈值都要重算半小时 | **[`bio-code`](./bio-code/)** | 上下分段清晰、耗时计算与画图分离的可读脚本 + 静态规则检查报告 |
| 导出科研 PDF 图后经常出现文字压线、图例文案不规范、四周白边太宽，或想先看预览再选图型 | **[`plot-agent`](./plot-agent/)** | PDF 矢量几何与文案硬检查报告 + 无损裁白边 + 本地 SFL 图库接入脚本 |

### 已开源模块一览

| 模块 | 当前版本 | 核心职责 | 自带工具与验证情况 |
|---|---|---|---|
| **[`cherry-pick`](./cherry-pick/)** | `v3.4.4` | 先定约 3 篇参考骨架（默认顶刊，按需切换毕业/MVP 复刻并分层过滤防膨胀），沿着完整 `Figure A → F` 顺序每次只推 1–3 张图，再生成离线双栏网页带读审图 | `build_workbench.py`、`check_plot_spec.py`、`lint_figure_pdf.py`、`27 项` 自动回归检查 |
| **[`bio-code`](./bio-code/)** | `v1.2.1` | 先查官方教程与本机包内文档再动笔，按线性风格把耗时计算和取数画图彻底拆成两段脚本（默认无主标题、`cairo_pdf` 1:1 线宽模板） | `audit_bio_script.py` 静态检查脚本、`15 项` 单元测试 |
| **[`plot-agent`](./plot-agent/)** | `v1.4.2` | 协同本地开源图库 SFL 按 22 类几何图型选图，提供 `plotdata` 顶刊口径审计、原型锚定双轴一致性硬规（5 类常驻图型家族）、单主估计值反过度防御森林图规范、真实文献防空中楼阁协议、确定性 PDF/源码硬检查与无损裁白边 | `figure_lint.py`、`trim_whitespace.py`、`sfl_bridge/` 桥接脚本、自动化测试集（`82` 项通过，`4` 项可选环境跳过） |

在完整课题里，这三个模块可以先后串联：先用 **`cherry-pick`** 确定每一步做什么分析、对标哪篇顶刊哪张图、在哪里停下来看图拍板；再用 **`bio-code`** 规范实际落地的 `.R`、`.py`、`.Rmd`、`.qmd` 和计算集群作业脚本，把重算与画图隔离；最后由 **`plot-agent`** 协同本地视觉案例库 **Scientific Figure Library（SFL，开源科研图表预览与代码管理库）** 选定图型模板，并在导出 PDF 后从底层矢量框把字号、重叠碰撞、图内图例文案和多余白边卡住。

---

## 实拍效果与验证结果

### 离线双栏审图网页实拍

下面这张截图是由 [`cherry-pick/scripts/build_workbench.py`](./cherry-pick/scripts/build_workbench.py) 在公开的模拟单细胞数据上实际生成的离线 HTML 页面（原像素截取，不含任何未发表课题数据）：

<p align="center">
  <img src="./assets/readme/showcase-workbench.png" width="100%" alt="cherry-pick 离线双栏审图网页实拍截图：左栏按顺序展示分析图与带读说明，右栏对照完整文献原图">
</p>

这套页面围绕「组会汇报、导师审图、论文定稿」三个具体场景设计，打开网页不查资料就能看懂：

- **顺着人看图的顺序讲清每张图**：每张图上方先交代**「分析目的」**（为什么现在要画这张图）；紧贴图件正下方默认展开**「怎么看这张图」**和**「名词解释」**（指明横纵轴、颜色含义和首次出现的术语）；再往后给出**「核心意义与主线作用」**和**「下一步」**，只把冗长的原始数字明细与参数表折进按需抽屉。
- **左栏单流串联过程图与正图**：过程推导图和正文主图留在同一条时间线上，统一使用 `图1`、`图2`、`图1初版` 中文编号，并通过正图外框和角标区分角色（正图 `manuscript`、过程图 `process`、待补实验 `wetlab`、替代证据 `gap_bridge`）。顶栏提供**「正图目录」**和**「只看正图 / 查看全部」**切换，既方便溯源又适合汇报演示。
- **卡片标题简短并附带两行汇报要点**：每张图标题限制在 15 个汉字以内，直接写核心结论，下面固定给出**「图片内容」**和**「图片意义」**两句极简总结，整理组会幻灯片时可直接参考。
- **右栏整图对照 + 兼容浏览器批注**：右栏始终展示未裁剪的完整文献原图（`参考1`、`参考2`），切换左栏图卡时会自动高亮右侧对应的原图子图（Panel）和借鉴理由。电脑上装有 `answer-me-with-html`（`am.mjs`）和 Node.js 时会自动启用暖纸排版、卡片评论、段落标注和一键汇总回复；缺少该环境时自动生成纯 Python 单文件离线页面，断网也可直接打开。

### 实测与回归验证记录

- **`cherry-pick v3.4.4`**：内置 `27 项` 常见生信分析与图表错误自动回归用例（`RC01`–`RC27`），新增同图型原型锚点一致性拦截（`suite_prototype_anchor_consistency`）、主观臆断或拼合旧草稿视觉风格拦截（`no_subjective_or_stitched_visual_style`），保留单主估计值森林图阻断（`no_defensive_raw_adjusted_dual_estimate`）与同课题同图型纵向一致性校验（`suite_chart_family_consistency`：校验 `palette_id`、`ci_format`、`distribution_geom`、`title_policy`），修复多图卡节点下双栏 CSS Grid 越界并支持按课题目标双轨选骨架与分层索引防上下文膨胀。
- **`bio-code v1.2.1`**：内置静态检查脚本与 `15 项` 单元测试（默认绘图模板移除硬编码主标题，并修正 R `cairo_pdf` 线宽换算公式为 `pt / ggplot2::.pt`）。在 `v1.0.0` 阶段曾针对「空间转录组流程拆分」「已有 Bulk RNA-seq 脚本整理」「工程项目边界」三个独立场景做过对比评测：加载 `bio-code` 组检查通过率为 **100.0%**，未加载对照组为 **86.7%**（对照组出现了 1,600 余行重型封装及擅改旧脚本参数位置的问题）。
- **`plot-agent v1.4.2`**：补齐原型锚定纵向统一流程（每个常驻图型家族先锁唯一真实原型并登记 `SUITE_VISUAL_ANCHOR_REGISTRY.tsv`、共用单一辅助绘图函数，禁止盲目拼合多张旧草稿或主观改款）、连续顺序色阶按语义分离（未标准化 `Average expression` 与 `−log₁₀(FDR)` 显著性暖色阶区分），并沉淀 SFL MCP 实测检索避坑（查 `org.scientificfigurelibrary.local` 禁传 `codeStatus: "provided"`，补齐 `figure_library_get_candidate_images` 与 `figure_library_describe` 必传参数）；保留双轴一致性硬规、单主估计值森林图 Tier-1 硬门禁、汇报句式主标题、原始库 ID、后端 `snake_case` 字段与软件名占轴拦截；自动化测试集通过 `82 项` 用例（另有 `4 项` 依赖可选外部组件时按环境跳过）。

---

## 三大模块如何工作

### 1. `cherry-pick`：先定顶刊骨架，小步出图、人看图拍板

市面上常见的一键全自动生信流程，往往会在无报错的情况下悄悄跳过双联体过滤、漏做批次校正，甚至只截取前几十个基因应付运行限时；更常见的问题是研究者拿到一堆图之后，一旦在组会上被问到「过滤阈值怎么定的」或「为什么只看这一群细胞」，自己也很难回答清楚。

我们在实际课题里反复踩过四类坑：指令太笼统导致方向跑偏；模型自己编造没有顶刊依据的综合打分或星号；从十几篇文献东拼西凑图型导致整篇故事断节；以及为了应付设想中的审稿人，在样本很少的单细胞主图里强行做**伪批量（pseudobulk，即把每个样本的所有细胞压成一个均值来做组间检验，样本少时常会抹平真实信号）**或塞满稀疏样本点。

<p align="center">
  <img src="./assets/readme/why-cherry-pick.png" width="100%" alt="一键全自动工具与 cherry-pick 对比：前者容易跳过质控和批次校正且结果一问三不知，后者先对标顶刊小步推进、人看图拍板且参数全可查">
</p>

#### 为什么直接叫 `cherry-pick`

这个名字直白说明了研究边界：让 AI 负责查资料、拆分代码和出草图，而决定研究方向的关键判断必须由人来看图拍板。使用这个模块有三条不可跨越的底线：

- **绝不篡改原始数据**：不删改不利样本，也不伪造任何统计数字。
- **绝不降低统计标准**：所有分析指标与方法都必须有顶刊先例，不自造说不清原理的复合打分。
- **探索和展示严格分开**：内部探索时可以在顶刊认可的合法统计维度里找信号最清晰的一条；一旦锁定主线，必须用同一套口径跑完完整数据集，把样本分母与参数如实写进方法区和图注。

#### 四个核心步骤

<p align="center">
  <img src="./assets/readme/cherry-pick-workflow.png" width="100%" alt="cherry-pick 四个核心步骤：先定 3 篇对标顶刊、每次只跑 1–3 张图、双栏看图人拍板、24 项自动检查并裁白边">
</p>

1. **先读两类文献并锁定整套骨架**：一类文献找科学故事与研究空白，另一类严格匹配数据类型、分组设计和样本数。精读后选定约 3 篇顶刊正刊或主要子刊作为参考，写清楚借鉴、修改和放弃清单，默认沿着参考论文整套主图从前到后（`Figure A → F`）依次推进，不跳过上游推导只拼凑下游结果图。
2. **每次只跑 1 个逻辑节点（1–3 张图）**：把耗时计算和画图拆开写，先看简单草图确认路线没偏再进精修。遇到路线分歧时先出 1–2 张对比草图看图决策，切换重大统计口径前先留快照。
3. **在双栏离线网页里看图拍板**：每推进完 1 个节点立刻更新离线 HTML 审阅页，对照右侧完整文献原图确认逻辑连贯、没有提前剧透后续对象、同批比较方向一致后，才允许继续下一步。
4. **分角色审图并做程序硬检**：探索阶段用学生视角推进，收尾验收另开新会话切换导师与审稿人视角。画正式图前先跑 `check_plot_spec.py` 检查指标层级和单位是否混画；如果文献原图受数据结构限制无法直接复刻，优先使用 SFL 图库或 `SCOP`、`OmicVerse` 等主分析包自带可视化，不退化成粗糙自画图；成图后检查 7 项视觉清单，并用 `lint_figure_pdf.py` 检查源码与 PDF 文案（拦截会把文字转曲导致无法再编辑的 `showtext` 包以及非规范图例文案）再裁掉多余白边。主线存在明显争议时，还可按需开启「独立角色盲测出方案再对照审稿」或「多模型多数票仲裁」两个扩展模式。

---

### 2. `bio-code`：把耗时计算和画图拆开写，代码好读好改

AI 默认生成的生信代码往往带着浓重的工程开发习惯：要么把批次整合、差异检验和十几张画图塞进同一个上千行的大脚本里，要么动辄写出多层嵌套类和复杂的命令行参数框架。科研分析里大量时间都花在调整展示基因、换配色和微调图版上，一旦计算和画图绑死在一起，每次改一张图就要把前面耗时十几分钟甚至几小时的计算重跑一遍。

<p align="center">
  <img src="./assets/readme/bio-code-workflow.png" width="100%" alt="bio-code 两阶段拆分工作流：先查官方教程再写，第一部分把 01 质控整合与 02 差异分析等耗时计算分开保存完整原始结果，第二部分只读结果再出图、换配色几秒重跑">
</p>

[`bio-code/`](./bio-code/) 用五条直白的约定解决这个问题：

1. **先查真实教程再编排阶段**：动笔前先通过文档工具（如 Posit `btw`、`Context7`）、联网教程或 R/Python 本机自带帮助（如 `vignette()`）核对函数签名和常见做法，再按「数据读入与质控 → 预处理与校正 → 核心建模或检验 → 下游结论展示」依次输出诊断图和结果图。
2. **两段式拆分：耗时计算和画图分开写**：第一部分按不同耗时环节拆成独立编号脚本（`01_...`、`02_...`），跑完马上把**完整、未截断**的数据对象与统计全表落盘保存；第二部分只读取这些结果文件，在画图脚本里完成筛选排序，整理出画图专用的数据表（`plot data`）再保存图片。日后改样式或改阈值只要几秒重跑第二部分。
3. **计算集群多步脚本放进同一个作业**：存在前后依赖的顺序步骤，统一写进同一份 Slurm 作业脚本里顺序串联运行（`01 && 02 && 03`），避免拆分过多并发小作业占满个人队列名额。
4. **自上而下线性书写，方便人眼查错**：参考 Stata do-file 习惯直接往下写，简单筛选和读写尽量保持在每行 40–80 个字符以内，多参数画图函数垂直分组缩进。正文按 Positron 和 RStudio 都能识别的 `# === 第一部分 ===` 大纲注释分段，关键过滤位置就地打印维度或分组计数。整理几百行旧长脚本时，保持原有阈值、方法与输出完全不变。
5. **只留科学信息与可编辑矢量图**：图面不露内部布尔变量或图底筛选注脚；提供 Matplotlib（`pdf.fonttype = 42`）与 R `cairo_pdf`（禁 `showtext`）最小模板，并内置只依赖 Python 标准库的 `audit_bio_script.py` 静态审计工具及 `15 项` 单元测试。

---

### 3. `plot-agent`：选图在本地 SFL 图库，质检和规矩在 PlotAgent

过去我曾把上百套绘图案例、预览图和检查规则全堆在同一个仓库里，代码与文件迅速膨胀。后来我将所有可检索的画图案例拆进本地开源项目 **[Scientific Figure Library（SFL）](https://github.com/xuzhougeng/ScientificFigureLibrary)**——这是一个专门用来集中存放科研图代码、生成缩略图并按类别浏览挑选图型的本地资源库；而在 [`plot-agent/`](./plot-agent/) 里只保留轻量的视觉规范、具名色板注册表、PDF 矢量质检与无损裁白边引擎。两者构成清晰配合：**选图在本地 SFL 图库，质检和规矩在 PlotAgent**。

在我个人长期维护的 SFL 库里，除了接入开源生信可视化仓库 **[openbiox/Bizard](https://github.com/openbiox/Bizard)**（包含上千个可复现图表代码与 `.qmd` 教程）外，我还按 22 个几何图型大类收进了自己科研与学习生涯积累的约 200 个常用案例。出于对各案例原作者版权与许可协议的尊重，本仓库**不直接分发**任何第三方或个人整理案例原件，而是把提炼出来的 **22 类几何图型分类体系、检索关键词表、接入教程，以及去除个人路径后清洗干净的批量桥接工具** 开源在 [`plot-agent/scripts/sfl_bridge/`](./plot-agent/scripts/sfl_bridge/) 中，方便你按需把自己部署的 SFL 与公开案例快速连起来。即使不装 SFL，`plot-agent` 也能单独当作科研 PDF 检查与裁白边命令行工具使用。

<p align="center">
  <img src="./assets/readme/plot-agent-workflow.png" width="100%" alt="PlotAgent 与本地 SFL 图库协同流程：左侧在本地 SFL 浏览开源 Bizard 与个人 22 类脚本预览并改编，写入项目脚本后由右侧 PlotAgent 检查文字重叠与压线、拦非规范图例文案并无损裁掉多余白边">
</p>

1. **30 条确定性 PDF 矢量与源码静态检查（`plotagent.figure_lint`）**：直接读取导出 PDF 中的文字坐标框、矢量线段和低分辨率渲染像素，实测文字之间是否重叠、标签是否压到坐标轴或曲线、字号是否落在论文发表（7–12 pt）或幻灯片汇报（14–20 pt）允许区间、字体是否全部可编辑且无衬线、四周白边是否超标（单侧 > 10% 或总外围空白 > 22%）。同时硬拦截图内中文字符、底部出现 `Target pool:` 等筛选过程注脚，以及 `plot legend`/坐标轴里的脚本拼接词与内部缩写。
2. **无损紧裁多余白边（`plotagent.trim_whitespace`）**：先收紧代码层边距，再调用开源工具 `pdfCropMargins`（环境缺省时回退到 `PyMuPDF` 裁切框计算）将多余白边压紧到均匀 4 pt 留白，保留全部矢量文字可编辑性，并支持同步导出 300 dpi 预览 PNG 复验。
3. **8 套来源中立科研色板与具名映射**：内置 `palette_registry.py` 和 `accepted_palettes.yaml`，整理 `okabe_ito`、`paul_tol`、`viridis`、`crameri`、`scico`、`cmocean`、`scicomap` 与 `colorspace_hcl` 8 套常用色带，要求按细胞亚群或分组名字显式绑定颜色，不因取子集而重新洗牌配色。
4. **22 类几何图型分类与 SFL 桥接脚本**：在 [`references/figure-taxonomy-22.md`](./plot-agent/references/figure-taxonomy-22.md) 定义热图矩阵（`HMP`）、小提琴/箱线分布（`DST`）、森林区间（`FOR`）、桑基流向（`FLW`）、拟时序轨迹（`TRJ`）等 22 个几何大类检索口径，并提供 `collect_bizard.py`、`prepare_local_cases.py` 和 `publish_to_sfl.mjs`（支持先在临时沙箱用 `--mode preflight` 试跑验证，再安全写入本地 SFL）。

---

## 安装与 5 分钟上手

### 运行环境与可选依赖

- **必需**：Python `3.10+`。`cherry-pick` 与 `bio-code` 核心检查与 HTML 生成只依赖 Python 标准库；`plot-agent` 中的案例采集与本地梳理脚本同样零第三方依赖，仅 `publish_to_sfl.mjs` 发布脚本需要 Node.js `18+`。
- **无需密钥或云端账号**：所有检查脚本与网页构建都在本机运行，不携带也不回传科研数据。
- **按需选装**：
  - 需要离线审图网页的卡片评论、段落标注和一键汇总回复：本机安装 Node.js 与 `answer-me-with-html`（`am.mjs`）。
  - 需要对导出 PDF 做矢量碰撞检测与无损裁白边：`pip install PyYAML "PyMuPDF>=1.24,<2" pdfCropMargins Pillow`（`PyMuPDF` 遵循 GNU AGPL-3.0、`pdfCropMargins` 遵循 GNU GPL-3.0，由使用者按需装入自己环境，详见 [第三方许可说明](./plot-agent/THIRD_PARTY_NOTICES.txt)）。
  - 需要先看图表缩略图预览再改代码：按 [SFL 接入指南](./plot-agent/references/sfl-ecosystem-guide.md) 在本机部署 `xuzhougeng/ScientificFigureLibrary`。

### 1. 克隆仓库并一键验证全部内置测试

```bash
git clone https://github.com/xiaojinlucky/meta-bio-kit.git
cd meta-bio-kit

# 运行 cherry-pick 的 26 项常见错误自动回归检查（预期输出：26/26 PASS, 0 FAIL）
python cherry-pick/scripts/run_regression_checks.py

# 运行 bio-code 的 15 项单元测试与公开脱敏检查（预期输出：Ran 15 tests ... OK）
python -m unittest discover -s bio-code/tests -v

# 运行 plot-agent 自动化测试（安装 PyMuPDF / pdfCropMargins / Pillow 后执行；预期 82 passed，4 skipped 视可选环境而定）
PYTHONPATH=plot-agent/src pytest plot-agent/tests -q
```

### 2. 安装到你的 AI 编程助手

可以让 AI 编程助手直接读取本仓库目录，也可以用 Node.js 社区工具 `skills` 一键安装（仅安装命令本身需要 Node.js）：

```bash
npx skills add xiaojinlucky/meta-bio-kit
```

或者直接把 [`cherry-pick/`](./cherry-pick/)、[`bio-code/`](./bio-code/) 和 [`plot-agent/`](./plot-agent/) 复制或软链到你的技能目录：

```bash
ln -s "$(pwd)/cherry-pick" ~/.agents/skills/cherry-pick
ln -s "$(pwd)/bio-code" ~/.agents/skills/bio-code
ln -s "$(pwd)/plot-agent" ~/.agents/skills/plot-agent
```

#### 对话调用参考示例

```text
# 1. 用 cherry-pick 梳理文献骨架并按步看图
请用 cherry-pick 帮我梳理这份多阶段单细胞数据的阳性主线：先区分生物学故事文献和数据结构文献，选定 3 篇顶刊核心论文并列出整套 Figure A→F 的对应清单。等我确认骨架后，再只跑第 1 步的前 2 张图，并刷新离线双栏审图网页。

# 2. 用 bio-code 拆分分析脚本或整理旧代码
请按 bio-code 规范把这套空间转录组流程拆成两段：第一部分把空间聚类和全量差异检验拆成独立脚本，分别保存完整原始结果；第二部分读取这些结果整理作图数据表并导出可编辑矢量 PDF；最后把所有顺序步骤写进同一份 Slurm 提交脚本。

# 3. 用 plot-agent 查导出 PDF 或从本地 SFL 挑模板
请用 plot-agent 检查刚导出的 figure_1a.pdf 和 plot_1a.R 有没有文字重叠、文字压线、非规范图例文案或多余白边；如果需要重选图型，先从本地 SFL 里按 HMP（热图矩阵）或 DST（分布图）检索预览图，确认合适后再改编脚本。
```

### 3. 各模块常用本地命令行

```bash
# --- cherry-pick：生成审图网页 & 图前图后检查 ---
# 初始化示例配置，并用 --out / --mirror 同时生成主版与小于 4.8 MiB 的压缩分享版网页
python cherry-pick/scripts/build_workbench.py --init ./my_workbench
python cherry-pick/scripts/build_workbench.py \
  --config ./my_workbench/workbench.json \
  --out ./my_workbench/review.html \
  --mirror ./my_workbench/review_light.html

# 画正式图前先核对指标层级、统计单位和图型来源
python cherry-pick/scripts/check_plot_spec.py --spec ./plot_spec.json

# 出图后检查源码与 PDF，并使用 --trim 裁白边、--sync-png 同步输出 300 dpi 预览 PNG
python cherry-pick/scripts/lint_figure_pdf.py ./figure_1a.pdf --code ./plot_1a.R --trim --sync-png

# --- bio-code：静态审计脚本或整个代码目录 ---
# 用 --strict 严格模式扫描混写计算画图、未拆多耗时步骤、个人路径、showtext 或缺大纲等问题
python bio-code/scripts/audit_bio_script.py ./my_analysis_scripts/ --strict

# --- plot-agent：PDF 矢量质检、无损裁白边与 SFL 案例导入 ---
# 按发表终稿规范（--profile journal_final）运行 30 条检查；幻灯片汇报可改为 --profile presentation
PYTHONPATH=plot-agent/src python -m plotagent.figure_lint --profile journal_final ./figure_1a.pdf ./plot_1a.R

# 无损裁掉多余白边并同步导出 300 dpi 预览图
PYTHONPATH=plot-agent/src python -m plotagent.trim_whitespace ./figure_1a.pdf --sync-png

# 从 openbiox/Bizard 试拉 20 条公开案例（--max-items 20）与整理自己收藏的案例目录
python plot-agent/scripts/sfl_bridge/collect_bizard.py --out-dir ./sfl-staging/bizard --max-items 20
python plot-agent/scripts/sfl_bridge/prepare_local_cases.py --cases-dir ./my_cases --out-dir ./sfl-staging/local
```

---

## 仓库目录与 27 项自动检查

```text
meta-bio-kit/
├── README.md
├── LICENSE
├── assets/readme/                      # 首页手绘概念插画（5 张）与工作台实拍截图（1 张）
│   ├── hero.png
│   ├── showcase-workbench.png
│   ├── why-cherry-pick.png
│   ├── cherry-pick-workflow.png
│   ├── bio-code-workflow.png
│   └── plot-agent-workflow.png
├── cherry-pick/                        # 模块 1：v3.4.4 · 分析主线梳理与离线双栏审图
│   ├── SKILL.md                        # 技能主说明、师兄带读与去 AI 味第一铁律及四阶段流程
│   ├── README.md                       # cherry-pick 独立说明
│   ├── references/                     # 文献参考、分步方法、审图清单、阅读层规范与 27 项检查用例
│   ├── assets/                         # 离线页面样式表与左右联动脚本
│   └── scripts/
│       ├── check_plot_spec.py          # 画图前检查指标层级、统计单位、图型来源与图例文案格式
│       ├── build_workbench.py          # 生成离线双栏 HTML 页面、带读卡片与压缩分享镜像
│       ├── lint_figure_pdf.py          # 检查绘图代码与 PDF 文案，并用 pdfCropMargins 裁白边
│       ├── check_public_config.py      # 扫描公开页面是否残留内部路径或内部字段词
│       ├── upgrade_workbench_html.py   # 将旧版双视图工作台 HTML 原地平滑升级为单流带读版
│       ├── run_regression_checks.py    # 运行 27 项常见错误自动回归检查（RC01–RC27）
│       └── verify_reading_layer.py     # 可选的浏览器阅读层排版与交互验收脚本
├── bio-code/                           # 模块 2：v1.2.1 · 计算与画图拆分、线性科研脚本规范
│   ├── SKILL.md                        # 技能主说明、三种使用模式与核心规范
│   ├── README.md                       # bio-code 独立说明
│   ├── references/
│   │   ├── linear-scripting-guide.md   # 实战型编排、两段式拆分、行宽排版、路线总纲与旧脚本整理
│   │   ├── scientific-plot-basics.md   # 科学表达规范、配色方案与 R/Python 矢量图导出模板
│   │   └── examples-before-after.md    # 含阶段诊断图与结果图拆分的 R/Python 正反对比示例
│   ├── scripts/
│   │   └── audit_bio_script.py         # 仅依赖标准库的科研脚本静态检查工具（R/Py/Rmd/qmd/Slurm）
│   └── tests/
│       └── test_audit_bio_script.py    # 15 项单元测试与公开文本脱敏检查
└── plot-agent/                         # 模块 3：v1.4.2 · 原型锚定双轴一致性、SFL 检索避坑与 PDF 质检
    ├── SKILL.md                        # 技能主说明与四步出图质检协同流程
    ├── README.md                       # plot-agent 独立说明（含 SFL 协同与版权边界说明）
    ├── pyproject.toml                  # Python 包定义与命令行入口声明
    ├── THIRD_PARTY_NOTICES.txt         # PyMuPDF（AGPL-3.0）与 pdfCropMargins（GPL-3.0）第三方许可说明
    ├── references/                     # 视觉基线、尺寸与图内图例边界、22 类图型与 SFL 接入指南
    ├── src/plotagent/                  # figure_lint.py、trim_whitespace.py、palette_registry.py 及规则库
    ├── scripts/sfl_bridge/             # collect_bizard.py、prepare_local_cases.py、publish_to_sfl.mjs
    └── tests/                          # PDF 碰撞、规则契约、色板、无损去白边与桥接脚本测试集
```

### `cherry-pick` 内置的 26 项自动回归检查（`RC01`–`RC26`）

我们在真实课题中反复遇到过 26 类典型问题，现已全部写成可自动复测的回归用例（运行 `python cherry-pick/scripts/run_regression_checks.py`）：

- **避免过度统计防御与无关对照（`RC01`、`RC02`、`RC08`）**：拦截少数生物学重复样本上强行做单细胞伪批量、多分组主图塞满稀疏样本点、主图混入无关防御对照或未显著探索阴性行。
- **守住指标层级和统计单位（`RC04`、`RC05`、`RC06`、`RC07`、`RC11`）**：拦截一级细胞大类与二级亚类混在同一对比轴、多种量纲硬压进 0–1 轴、表达量与阳性率共用同一色阶、自造无顶刊先例的复合指标；带有各自独立标尺与独立图例的多轨道复合图则正常放行。
- **保持文献主线与因果一致（`RC03`、`RC13`、`RC17`、`RC18`）**：拦截跳过上游 `Figure A–C` 只拿孤立下游 `D/F` 拼图、一口气跳过人看图确认门禁、上游图提前剧透后续研究对象或同批对比方向倒挂，以及借外部数据验证前不核对疾病和细胞背景。
- **保证师兄带读可读性与去 AI 味（`RC19`、`RC20`、`RC21`、`RC24`）**：强制每张图配齐「核心意义与主线作用」与三层渐进披露（防数字墙堆积），按照「分析目的 → 看图 → 怎么看这张图+名词解释 → 核心意义 → 下一步」排布，并对缺失带读、未解释陌生缩写、「柱 1 / 聚类粒度」类翻译腔以及「把图织进主线」类死物配活人动作写法发出提醒。
- **守住画图规范、双轴一致性、图例文案与交付边界（`RC09`、`RC10`、`RC12`、`RC14`、`RC15`、`RC16`、`RC22`、`RC23`、`RC25`、`RC26`）**：校验复刻受限优先走 SFL 或 `SCOP`/`OmicVerse` 原生图而禁退化手搓图；在 `check_plot_spec.py` 与 `lint_figure_pdf.py` 双端硬拦截脚本拼接串、内部缩写、误差棒/排序/作者年份/样本比例括号、`Fraction (%)` 单位冲突、`showtext` 毁文字层、图底方法注脚、未校正与校正双口径森林图叠加（`no_defensive_raw_adjusted_dual_estimate`）与同课题同图型纵向漂移（`suite_chart_family_consistency`）；同时核验左栏单流排版、多图卡双栏轨道防越界与步骤芯片条横滚、禁内部词泄露与技能边界（止步于离线 HTML，不越界生成 Word 或加密包）。

---

## 常见问题与适用范围

### Q1：直接叫 `cherry-pick`，和学术不端里「只挑好看的结果」有什么区别？

区别在于前面写明的三条硬底线：不篡改原始数据、不降低统计标准、不自造指标。真实的生物医学数据大多存在噪声，我们是在顶刊检验过的合法统计维度里找出信号最清楚的视角，再用同一标准跑完完整数据集。主图里去掉的只是干扰表达的冗余装饰，全部样本量、分母、参数与未显著信息依然会在方法区、图注与辅助记录里如实保留。

### Q2：为什么 `bio-code` 要求把耗时计算和画图拆得这么开？

因为实际分析里大多数反复修改都落在调配色、换展示基因上限、改坐标轴标签和重排版面这些画图环节上。如果把它们和动辄运行十几分钟乃至数小时的聚类整合、拟时序拟合、互作推断混写在同一份文件里，每次调图都要重算上游结果。只要把两部分明确拆开，第一部分保存完整未截断的数据，第二部分改图重跑就只需要几秒钟。

### Q3：`cherry-pick`、`bio-code` 和 `plot-agent` 各自明确不管什么？

- **`cherry-pick`** 负责文献主线规划、小步推进节奏、画图前层级与单位核对、轻量源码/PDF 检查以及离线双栏审图 HTML 构建；它**不负责**代写论文全文、导出 Word 稿件、打包合作者加密材料，也不负责给单张已有终图单独微调字体排版。
- **`bio-code`** 负责科研脚本的教程顺序编排、计算与画图拆分、线性书写风格、Positron/RStudio 大纲注释与基础矢量导出默认；它**不负责**构建重型软件工程框架，也不替代跨文献科研主线梳理。
- **`plot-agent`** 负责本地 SFL 案例生态对接、22 类图型检索规范、8 套色板与具名颜色管理、30 条 PDF 矢量与源码检查以及无损裁白边；它**不负责**打包分发第三方案例原件，也不代替上游统计建模或替代研究者本人打开图片核实科学结论。

### Q4：`plot-agent` 为什么不直接附带作者收集的那约 200 个画图案例与 Bizard 源码？

第三方公开图库和作者个人日常收集的各类可视化案例各自都有原作者与独立的开源或参考许可限制，部分案例适合研究学习、不适合由第三人直接打包二次分发。为了既遵守版权规则又能让大家用上同款选图体验，本仓库只开源按 MIT 协议完全清晰归属自研的 **22 类几何图型分类体系、检索与接入指南，以及清洗好的导入桥接脚本**。你可以用它们安全地把公开的 `openbiox/Bizard` 或你自己的脚本文件夹导入本地 SFL。

---

## 相关仓库、作者与开源协议

### 与其他公开仓库的分工

- [`xiaojinlucky/skills`](https://github.com/xiaojinlucky/skills)：面向生物医学与生信研究生的通用科研方法技能（选题、开题、文献综合与答辩梳理）。
- **`xiaojinlucky/meta-bio-kit`**（本仓库）：用于单细胞与空间组学分析主线梳理、科研脚本拆分与导出图表质量核检的工具箱（已开源 `cherry-pick`、`bio-code` 和 `plot-agent`）。
- [`xiaojinlucky/ai-paper-reading`](https://github.com/xiaojinlucky/ai-paper-reading)：用 AI 精读生命科学机制论文的工作方法、提示词与原文核查实例。

### 作者与交流

- 小红书：**做科研的Meta师兄**（中山大学医学博士，专注单细胞与空间多组学及科研 AI 工具实战）。
- 欢迎在 [Issues](https://github.com/xiaojinlucky/meta-bio-kit/issues) 提交你在使用生信流程、脚本拆分或导出科研 PDF 时遇到的真实问题，一起补充自动检查用例。
- 本仓库自有文档、规范与代码按 [MIT License](./LICENSE) 开源（外部按需安装的第三方工具适用其各自许可，详见 [`plot-agent/THIRD_PARTY_NOTICES.txt`](./plot-agent/THIRD_PARTY_NOTICES.txt)）。
