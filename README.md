<p align="center">
  <img src="./assets/readme/hero.png" width="100%" alt="meta-bio-kit：做科研的Meta师兄生信分析 AI 工具箱，已开源 cherry-pick、bio-code 和 plot-agent 三个工具">
</p>

<p align="center">
  <strong>做科研的Meta师兄</strong> · 用于单细胞和空间组学分析的 AI 工具箱（已开源 <code>cherry-pick</code>、<code>bio-code</code> 和 <code>plot-agent</code>）<br>
  <a href="#已开源的模块">模块概览</a> ·
  <a href="#cherry-pick梳理分析主线与离线审图">cherry-pick</a> ·
  <a href="#bio-code把耗时计算和画图拆开写">bio-code</a> ·
  <a href="#plot-agent协同-sfl-选图用确定性检查把好出图关">plot-agent</a> ·
  <a href="#仓库目录与-18-项常见错误检查">目录与检查项</a> ·
  <a href="#安装和使用">安装和使用</a> ·
  <a href="#常见问题与适用范围">常见问题</a>
</p>

---

## 已开源的模块

我们在真实的单细胞和空间组学课题里，总结出了一套稳定的分析习惯、脚本写法和审图方法。这个仓库把这些方法整理成了独立的技能包，方便你直接装进常用的 AI 编程助手里使用：

| 模块 | 当前版本 | 主要用途 | 自带工具与测试 |
|---|---|---|---|
| **[`cherry-pick`](./cherry-pick/)** | `v3.2.4` | 先选定约 3 篇顶刊作为参考，按整套 `Fig. A→F` 的逻辑顺序推进分析，每次只出 1 到 3 张图，再生成离线双栏 HTML 页面对照审图 | `build_workbench.py`、`check_plot_spec.py`、`lint_figure_pdf.py` 及 18 项自动检查 |
| **[`bio-code`](./bio-code/)** | `v1.2.0` | 先查阅官方教程与本机包内文档，顺着实战推文顺序列出阶段和诊断图清单，再按线性风格把耗时计算和取数画图拆开写 | `audit_bio_script.py` 静态检查脚本及 14 项单元测试 |
| **[`plot-agent`](./plot-agent/)** | `v1.0.0` | 协同开源 SFL 图库选型（附 Bizard 与个人案例桥接脚本），用 30 条确定性 PDF 矢量几何/文案规则把关，并无损裁掉多余白边 | `figure_lint.py`、`trim_whitespace.py`、`sfl_bridge/` 与自动化测试集 |

在真实课题中，这三个模块可以先后配合。你先用 **`cherry-pick`** 确定每一步该做什么分析、对标哪篇论文的哪张图、什么时候停下来人工看图确认；再用 **`bio-code`** 规范实际写出来的 `.R`、`.py`、`.Rmd`、`.qmd` 和批处理脚本，把限速计算和画图拆开；最后由 **`plot-agent`** 协同开源本地图库 [Scientific Figure Library（SFL）](https://github.com/xuzhougeng/ScientificFigureLibrary) 选定图型模板，并在出图后从 PDF 矢量层把字号、碰撞、图内图例表达和白边卡住。

---

## `cherry-pick`：梳理分析主线与离线审图

现在市面上有不少工具主打「一键全自动科研」或「零代码几天发 SCI」。真正做过单细胞或空间转录组课题的人都知道，靠全自动流程凑出来的多半是半成品。研究者对自己拿到的图根本不熟，到了组会或审稿阶段，别人只要问一句「为什么选这群细胞」或者「过滤阈值怎么定的」，就很容易答不上来。

还有一类问题更隐蔽。代码运行完全没有报错，图看起来也挺整齐，但 AI 悄悄跳过了双联体过滤，或者漏做了批次校正；有时为了不超时，AI 甚至只截取了前 30 个基因应付过去。

根据实际课题里的经验，AI 做生信分析最常出现以下四种问题：

1. **指令太笼统，方向跑偏**：只给一句宽泛的要求，AI 跑出来的分析路线往往和真正的科学问题对不上。
2. **自己编造指标**：哪怕你指定了分析包和参数，模型有时还是会自己编一个综合打分或自定义星号，甚至把代码里的筛选条件和内部缩写直接印在图底部。
3. **跨论文拼凑，故事连不上**：只是笼统要求参考顶刊，AI 可能会从十几篇论文里各挑一张图拼在一起。单看每一张都有出处，但连起来讲不通一条完整的生物学逻辑。
4. **为了防审稿人而堆砌无关内容**：比如在单细胞差异分析里强行按样本做伪批量，或者在看组间差异的主图上塞满稀疏的样本散点和 `n=1` 标记。这些不影响核心结论的细节摆上主图后，既容易引出琐碎争议，也会拖慢研究生的推进节奏。

<p align="center">
  <img src="./assets/readme/why-cherry-pick.png" width="100%" alt="一键全自动工具与 cherry-pick 对比：前者容易漏做质控且一问三不知，后者先看图拍板让方向不跑偏">
</p>

### 为什么直接叫 `cherry-pick`

我们希望把边界划清楚：让 AI 去做它擅长的探索和写代码，而决定研究方向的关键环节，必须由研究者亲自看图确认。

之所以直接把第一个模块命名为 **`cherry-pick`**，是因为对一线生信研究生来说，只要守住原始数据和统计规范的底线，从庞大的多组学结果里挑出最清楚、逻辑最顺的一条阳性主线，并整理成固定做法，本来就是日常研究的核心工作。叫这个名字，最贴近大家平时梳理主线的真实想法。

同时，使用这套流程时有三条明确的底线：

- **绝不篡改原始数据**：不删改不利样本，不造假。
- **绝不降低公认的统计标准**：用到的分析方法和指标都要有顶刊先例，不自己编造说不清原理的综合打分。
- **探索和展示严格分开**：内部探索时，你可以在顶刊认可的多种合法统计维度里，找出信号最清晰的一条。一旦确定了主线，对外展示就必须用这套口径跑完整个数据集，不能只挑局部结果，同时把完整参数和样本信息如实写进方法区和图注。

### 离线双栏审图页面实拍

下面这张截图，是我们用 [`cherry-pick/scripts/build_workbench.py`](./cherry-pick/scripts/build_workbench.py) 在公开的模拟单细胞数据上实际生成的离线 HTML 页面（不含任何未发表的课题数据，原像素截取）：

<p align="center">
  <img src="./assets/readme/showcase-workbench.png" width="100%" alt="cherry-pick 离线双栏审图页面实拍截图：左栏按顺序展示分析图与简短要点，右栏对照完整文献原图">
</p>

这个离线 HTML 页面主要面向组会汇报、导师审图和论文定稿三个场景：

- **左栏按顺序放所有图，正图和过程图放在同一条线上**：过程推导图和论文正图都留在同一个列表里，方便看清筛选过程。图号统一用 `图1`、`图2`、`图1初版` 这类中文编号，并用 `card_role`（`manuscript`、`process`、`wetlab`、`gap_bridge`）区分角色。如果你把 4 张以上的图全标成论文正图，脚本会自动报错提醒，避免误标。
- **支持「正图目录」和一键切换**：想复查推导过程时，可以看全部图片；到组会汇报时，点一下顶栏的「只看正图」，就能隐藏过程图，只保留核心论文图。
- **标题简短，并附带两句 PPT 要点**：每张图的标题都控制在 15 个字以内，直接说结论，不塞软件名和过滤条件。标题下面紧跟两句极短的说明，分别是**「图片内容」**（`ppt_content`）和**「图片意义」**（`ppt_takeaway`）。整理组会 PPT 时可以直接复制过去，方便导师和师兄一眼看明白。
- **按组会汇报的习惯写说明**：正文统一分成**「分析目的 / 核心发现 / 引出下文 / 结果局限」**四段，默认隐藏脚本变量名和内部筛选词。
- **右栏放完整的文献原图做对照**：右栏展示核心参考文献未裁剪的完整整图（`参考1`、`参考2`）。当你切换左栏的图卡时，右栏会自动高亮对应的 `Panel` 和参考理由，避免只截一个小图导致断章取义。
- **支持批注，也能脱离 Node.js 运行**：如果电脑上装了 `answer-me-with-html`（`am.mjs`），页面会自动启用暖纸排版、三套主题、卡片评论、段落标注和一键汇总回复；如果环境里没有 Node.js，脚本会自动切换成内置的纯 Python 单文件版本。

### 四个核心步骤

<p align="center">
  <img src="./assets/readme/cherry-pick-workflow.png" width="100%" alt="cherry-pick 四个核心步骤：先定 3 篇文献、每次出 1-3 张图、看图再拍板、18 项自动检查">
</p>

1. **先选两类文献定好方向**
   把参考文献分成两类来读。第一类用来找研究空白和创新点，关注生物学故事；第二类按数据类型、分组设计和样本量来精准匹配，关注分析结构。精读之后，选定约 3 篇顶刊正刊或主要子刊作为参考骨架，写清楚哪些地方直接借鉴、哪些要修改、哪些放弃。后续分析和画图尽量沿着参考论文 `Figure A → F` 的完整顺序往下做，不要跳过前面的推导，只挑后面的某张图来凑。
2. **每次只推进一个小步骤（学生视角）**
   不要让 AI 一口气跑完十几张图还顺带精修。只要第一步方向错了，后面的图全都会白做。每次只做 **1 个逻辑节点（1 到 3 张核心图）**：先把耗时的计算结果保存成文件，再用简单脚本快速画出草图。如果遇到 A/B 两种做法拿不准，就分别画 1 到 2 张草图，直接看图决定，不要靠读大段文字去猜。准备换大方向重新探索之前，先留一份快照。
3. **在双栏 HTML 页面里人工确认**
   每个步骤跑完，立刻刷新离线 HTML 页面。左边看你自己的分析图，右边对照核心文献的原图。只有你亲自确认方向没跑偏、前面没有提前泄露后面的结论、同一批图的比较方向一致，再去做视觉精修，或者进入下一步。
4. **换独立会话审稿，并配合脚本检查**
   不要让同一个聊天窗口里的模型既负责出图、又负责挑刺。探索期用学生视角推进，审图时另开独立上下文，换导师或审稿人视角来检查。动笔画图之前，先运行 `check_plot_spec.py` 检查不同生物学层级有没有混在同一根轴上，或者不同单位的数据有没有硬塞进同一套标尺里。如果某张文献原图暂时复刻不了，优先选成熟开源分析包自带的可视化模板，不要退化成粗糙的自画图。成图后从线条、排版、文字、字号、图例、配色和信息密度 7 个方面逐项核对，并用 `lint_figure_pdf.py`（底层调用开源工具 `pdfCropMargins`）自动裁掉四周多余白边。遇到争议较大的节点，也可以按需开启「独立 Agent 盲测出方案再对照审稿」或「多模型多数票裁决」这两个可选模式。

---

## `bio-code`：把耗时计算和画图拆开写

AI 默认写出来的生信脚本，往往带着很重的软件工程习惯。常见的情况有两种：一种是把批次整合、差异检验、通路富集和十几张图全塞进同一个几百行的大文件里；另一种是动不动就写 `class PipelineManager`、`argparse` 和几十行封装函数。

这种写法在科研里返工成本很高。你只是想换个配色、改一下展示的 Top 基因数量，或者调整一下 `plot data` 的格式，结果不得不把前面耗时十几分钟甚至几小时的计算全部重跑一遍。而且代码层层套娃，普通研究生也很难逐行看懂、自己微调参数。

<p align="center">
  <img src="./assets/readme/bio-code-workflow.png" width="100%" alt="bio-code 两段式拆分流程：第一部分分步运行限速步骤并保存完整数据，第二部分读取数据整理 plot data 并随时重画">
</p>

[`bio-code/`](./bio-code/) 通过一套清晰的写作规范和静态检查脚本，让代码回到好读、好改、方便复查的科研习惯：

1. **对照官方教程与通用阶段诊断图（实战型编排）**
   - 写新分析流程和图表前，先核实所用分析包的真实教程与常用做法：使用 Posit `btw`、`Context7` 等文档工具或联网检索官方 Vignette 与中文实战推文，也可以直接运行 `vignette(package = "...")` 等本机命令查看已安装版本的自带文档，先把接口参数和标准顺序确认清楚。
   - 动笔前先列出「教程阶段 ↔ 第一部分限速脚本 ↔ 第二部分画图脚本」对照清单，再按「数据读入与质控 → 预处理与校正 → 核心建模或检验 → 下游结论展示」四个通用阶段依次输出标准诊断图和结果图。不同领域的研究者顺着这套节奏看图，就能一眼看懂每一步有没有问题。
2. **把耗时的计算和画图明确拆成两部分**
   - **第一部分：分步运行限速步骤，保存完整数据**。把整合降维、全群差异检验、细胞互作、拟时序拟合、调控网络等耗时步骤，拆成按顺序编号的独立脚本（`01_...`、`02_...`）。每个脚本只做这一步的计算，然后把**完整、未截断的原始对象和统计全表**保存成文件（`.rds`、`.qs`、`.h5ad`、`.tsv`、`.csv`）。不要在上游计算时为了迁就某一张图，顺带把结果截断成 Top-N。
   - **第二部分：读取已保存的数据，整理 `plot data` 并画图**。画图脚本只读取第一部分保存好的文件，在内部完成筛选、取子集、排序汇总、宽长表转换和出图保存。以后想改颜色、换阈值、调版面，直接重跑第二部分就行，几秒钟出结果，完全不用重跑前面的耗时计算。
   - **集群上把顺序步骤放进同一个作业**：有前后依赖的多步脚本，写进**同一份** Slurm 脚本里按顺序执行（`01 && 02 && 03`），避免拆成好几个并发作业占满队列名额。轻量的画图脚本直接运行即可。
3. **自上而下线性书写，行宽舒适、分段清楚**
   - 参考 Stata do-file 的风格，从头到尾直白地往下写，保留名字清楚的中间对象。不强行套用 Black 或 PEP 8 的强制折行规则：简单的读写、筛选、选列和 `rename` 一行写完就行，日常每行自然保持在 40 到 80 个字符，不要把多层嵌套或十几个参数挤在超过 120 个字符的超长行里。参数较多的建对象和画图调用，按参数分组垂直对齐，每段保持 3 到 8 行，读起来不费力。
   - 如果脚本包含超过 3 个主要阶段，开头先用 2 到 3 行写清用途、运行环境和输入输出，再补一份极简路线总纲，正文用 Positron 和 RStudio 都能识别的大纲注释分段。在过滤和分组等关键位置，就地打印过滤前后的细胞数或 `value_counts()`。遇到容易出错的口径（比如人鼠基因前缀差异、计数矩阵放哪一层），在行尾补一句简短注释说明。
   - **整理旧长脚本时不改原结果**：给已有的长脚本补大纲和中文注释时，保持原来的阈值、统计方法、输出路径和计算结果完全不变，不加 `rm(list = ls())`、脚本内联装包语句或多余的测试打印。
4. **画布只展示科学信息，默认导出可编辑矢量图**
   - 图上显示的文字只讲生物学含义，不暴露内部布尔变量名，也不在图底部或边角印过滤阈值和方法注脚。规范里自带 Matplotlib（`pdf.fonttype = 42`）和 R `ggplot2`（`grDevices::cairo_pdf`、不用会把文字转曲的 `showtext`、显式设好 `axis.text` 和 `margin(3,3,3,3,"pt")`）的最小绘图模板，并支持调用开源工具 `pdfCropMargins` 自动裁掉四周多余白边。
5. **自带静态检查脚本，覆盖常见科研耗时场景**
   - 仓库里附带纯 Python 标准库写的检查脚本 [`bio-code/scripts/audit_bio_script.py`](./bio-code/scripts/audit_bio_script.py)，支持检查 `.R`、`.py`、`.Rmd`、`.qmd` 和 `.sbatch` 文件。除了检查单细胞与空间组学的计算/画图混写、多耗时步骤串行、清空工作区或脚本内装包、个人绝对路径、使用 `showtext`、彩虹色阶、图底注脚和拆碎 Slurm 作业之外，也覆盖 `DESeq2`/`edgeR`/共表达网络和机器学习超参搜索等通用科研耗时函数，并配有 14 项单元测试。
   - 在 `v1.0.0` 阶段，我们用空间转录组全流程拆分、已有 Bulk RNA-seq 脚本整理，以及 FastAPI 工程边界三个独立场景做过对照测试：加载 `bio-code` 组自动化检查通过率 **100.0%**，未加载技能组 **86.7%**（基线组在空间转录组任务里生成了超过 1,600 行的重型工程包装且缺中文大纲，在整理旧脚本任务里擅自改动了参数位置并多加了打印语句）。

---

## `plot-agent`：协同 SFL 选图，用确定性检查把好出图关

以前我们尝试把上百套画图模板、图片和规范规则全塞在同一个仓库里，维护起来很沉重。后来干脆把具体案例代码和预览图全部拆出去，交给了开源的本地图库项目 [Scientific Figure Library（SFL）](https://github.com/xuzhougeng/ScientificFigureLibrary)，只在 [`plot-agent/`](./plot-agent/) 里保留轻量的科研视觉规范、色板管理、确定性 PDF 矢量检查与去白边工具。依然叫这个名字，就是为了让它和 SFL 构成“**图库在 SFL，质检和规矩在 PlotAgent**”的协同分工。

我在日常工作里，往本地 SFL 接了开源仓库 [openbiox/Bizard](https://github.com/openbiox/Bizard) 上千个公开可视化案例，也把自己几年科研和学习积累下来的大约 200 个优质案例按 22 个几何大类收进了个人本地库。出于对原作者版权的尊重，这里不直接上传那些第三方案例原件，而是把沉淀出来的 **22 类几何图型分类体系、接入教程，以及清洗好的 Bizard 与个人脚本批量导入工具** 开源在 [`plot-agent/scripts/sfl_bridge/`](./plot-agent/scripts/sfl_bridge/) 中，方便你自己动手搭建和扩充 SFL 图库。如果暂时不接 SFL，`plot-agent` 单独拿来检查代码与 PDF、裁白边也同样可用：

1. **从 PDF 矢量层直接核对排版碰撞与规范文案（30 条确定性规则）**
   - `python -m plotagent.figure_lint` 不靠多模态模型看图猜，而是直接解析导出 PDF 里的文字框、矢量线段和像素墨迹：实测文字彼此有没有重叠、标签有没有压到坐标轴或数据线、字号是不是在论文（7–12 pt）或汇报（14–20 pt）允许区间、字体是否全部无衬线且可编辑、四周白边是否超标（单侧 > 10% 或外围总空白 > 22%）。
   - 同时硬拦截画布里混入中文、底部出现 `Target pool:` 或参数筛选漏斗注脚，以及 `plot legend`/坐标轴里的脚本拼接串和内部缩写。
2. **无损紧裁多余白边，并保留矢量文字层**
   - `python -m plotagent.trim_whitespace` 调用开源工具 `pdfCropMargins`（缺省时回退到 `PyMuPDF` 几何裁剪）自动把图框外大片空白收紧到 4 pt 均匀留白，不会把可编辑文字栅格化，还能顺便渲染出一份 300 dpi 的预览 PNG，方便再重跑 `figure_lint` 复验。
3. **8 套来源中立科研色板与具名颜色复用**
   - 内置 `palette_registry.py` 和 `accepted_palettes.yaml`，收录 Okabe–Ito、`paul_tol`、`viridis`、`crameri`、`scico` 等 8 套科研友好色带；规范里要求同一课题以细胞/分组名称显式绑定色值，不随子集筛选而重新打乱颜色顺序。
4. **配套 22 类几何分类体系与 SFL/Bizard 导入桥接脚本**
   - 在 [`references/figure-taxonomy-22.md`](./plot-agent/references/figure-taxonomy-22.md) 里梳理了热图矩阵（`HMP`）、分布图（`DST`）、森林区间（`FOR`）、桑基流向（`FLW`）、拟时序轨迹（`TRJ`）等 22 个几何大类及中英文检索词。
   - 配套的 `collect_bizard.py`、`prepare_local_cases.py` 和 `publish_to_sfl.mjs` 均已去除个人路径，支持先用 `--mode preflight` 在临时沙箱库演练，再安全导入你的本地 SFL。

---

## 仓库目录与 18 项常见错误检查

```text
meta-bio-kit/
├── README.md
├── LICENSE
├── assets/readme/                      # 首页概念插画与工作台实拍截图
├── cherry-pick/                        # 模块 1：分析主线梳理与离线双栏审图
│   ├── SKILL.md                        # 技能主说明与四步流程规范（适用于常见 AI 编程助手）
│   ├── README.md                       # cherry-pick 独立说明
│   ├── references/                     # 文献参考、分步方法、审图标准、页面规范与 18 项检查用例
│   ├── assets/                         # 离线页面样式表与左右联动脚本
│   └── scripts/
│       ├── check_plot_spec.py          # 画图前检查指标层级、统计单位和图型来源
│       ├── build_workbench.py          # 生成离线双栏 HTML 页面和压缩镜像
│       ├── lint_figure_pdf.py          # 检查绘图代码并用 pdfCropMargins 裁掉多余白边
│       ├── check_public_config.py      # 扫描公开页面里是否残留隐私或内部词
│       ├── run_regression_checks.py    # 运行 18 项常见错误自动检查
│       └── verify_reading_layer.py     # 可选的浏览器阅读体验与交互验收脚本
├── bio-code/                           # 模块 2：计算与画图拆分、线性科研脚本规范
│   ├── SKILL.md                        # 技能主说明、三种使用模式与核心规范
│   ├── README.md                       # bio-code 独立说明
│   ├── references/
│   │   ├── linear-scripting-guide.md   # 实战型编排、两段式拆分、行宽排版、路线总纲与旧脚本整理规范
│   │   ├── scientific-plot-basics.md   # 科学表达规范、配色方案与 R/Python 矢量图导出模板
│   │   └── examples-before-after.md    # 含阶段诊断图与结果图拆分的 R/Python 正反对比示例
│   ├── scripts/
│   │   └── audit_bio_script.py         # 14 条规则静态检查脚本（支持 R/Py/Rmd/qmd/Slurm）
│   └── tests/
│       └── test_audit_bio_script.py    # 14 项单元测试与公开文本脱敏检查
└── plot-agent/                         # 模块 3：视觉规范、SFL/Bizard 桥接与 PDF 矢量质检
    ├── SKILL.md                        # 技能主说明与四步出图质检协同流程
    ├── README.md                       # plot-agent 独立说明（含 SFL 与开源案例扩充方式）
    ├── pyproject.toml                  # Python 包定义与命令行入口声明
    ├── THIRD_PARTY_NOTICES.txt         # PyMuPDF（AGPL-3.0）与 pdfCropMargins（GPL-3.0）外部依赖说明
    ├── references/                     # 视觉基线、尺寸与 plot legend 边界、22 类图型与 SFL 接入指南
    ├── src/plotagent/                  # figure_lint.py、trim_whitespace.py、palette_registry.py 及规则数据
    ├── scripts/sfl_bridge/             # collect_bizard.py、prepare_local_cases.py、publish_to_sfl.mjs
    └── tests/                          # PDF 碰撞、规则契约、色板、去白边与桥接脚本测试集
```

### `cherry-pick` 内置的 18 项常见错误自动检查

我们在真实的单细胞和空间组学课题里遇到过 18 类高频问题，现已全部写成可自动运行的回归测试（`python cherry-pick/scripts/run_regression_checks.py`）。每次调整规则或更换模型之前，可以先跑一遍核对：

- **避免过度的统计装饰**：检查单细胞差异分析强行按样本做伪批量（`RC01`）、多分组主图塞入稀疏样本空心点（`RC02`）、主图混入无关防御对照行（`RC08`），发现即报错提示。
- **守住指标层级和统计单位**：检查一级细胞大类与二级亚类混在同一根轴上（`RC04`）、多种不同单位的指标硬压进 0–1 轴（`RC05`）、表达量与阳性率共用同一条色阶（`RC06`）、自造无文献依据的复合指标或内部缩写轴标（`RC07`），动笔画图前就会给出提醒；带有多条独立坐标轴的合法复合图会正常通过（`RC11`）。
- **保持文献主线和叙事顺序**：检查跳过上游 `Fig. A–C` 只拿下游孤立 `D/F` 拼图（`RC03`）、一口气跑完跳过人工看图确认（`RC13`）、上游图提前剧透下游目标或同批对比方向倒挂（`RC17`），以及外部公共数据没核对生物学背景或无顶刊先例的错位统计拼接（`RC18`）。
- **检查画图规范和交付边界**：检查复刻失败后退化成粗糙自画图（`RC09`）、绘图代码里含 `showtext` 或图底部印方法注脚（`RC12`）、左栏单流排版与防全部标成正图检查的端到端测试（`RC14`）、内部词泄露扫描（`RC15`），以及确认交付止步于离线 HTML、不越界塞进 Word 或加密打包（`RC16`）。

---

## 安装和使用

### 环境要求

- **必需**：Python `3.10+`。`cherry-pick` 与 `bio-code` 核心检查及离线 HTML 生成只依赖标准库；`plot-agent` 里的 Bizard/本地案例清单准备脚本也仅依赖 Python 标准库，SFL 发布脚本需要 Node.js `18+`。
- **无需配置 API Key 或账号**：三个模块均在本地运行，不带密钥，也不会往外传数据。
- **按需安装的可选工具**：
  - 想要卡片评论、段落标注和一键汇总回复：安装 `answer-me-with-html`（`am.mjs`）和 Node.js。
  - 想要运行 `plot-agent` 完整 PDF 矢量碰撞检查和自动裁白边：`pip install PyYAML "PyMuPDF>=1.24,<2" pdfCropMargins Pillow`（`PyMuPDF` 与 `pdfCropMargins` 按各自独立协议随用户环境安装，见 [第三方说明](./plot-agent/THIRD_PARTY_NOTICES.txt)）。
  - 想要检索上千个可视化模板并先看预览图再改编代码：按 [SFL 接入指南](./plot-agent/references/sfl-ecosystem-guide.md) 本地部署 `xuzhougeng/ScientificFigureLibrary`。

### 1. 克隆仓库并跑一遍全部测试

```bash
git clone https://github.com/xiaojinlucky/meta-bio-kit.git
cd meta-bio-kit

# 运行 cherry-pick 的 18 项自动检查（正常结果：18/18 PASS, 0 FAIL）
python cherry-pick/scripts/run_regression_checks.py

# 运行 bio-code 的 14 项单元测试（正常结果：Ran 14 tests ... OK）
python -m unittest discover -s bio-code/tests -v

# 运行 plot-agent 测试集（需在环境中装好 PyMuPDF / PyYAML / pdfCropMargins / Pillow / pytest）
PYTHONPATH=plot-agent/src pytest plot-agent/tests -q
```

### 2. 用 `cherry-pick` 生成审图页面和检查 PDF

```bash
# 初始化配置并生成离线双栏 HTML（加 --mirror 可同时生成 <4.8 MiB 压缩版）
python cherry-pick/scripts/build_workbench.py --init ./my_workbench
python cherry-pick/scripts/build_workbench.py \
  --config ./my_workbench/workbench.json \
  --out ./my_workbench/review.html \
  --mirror ./my_workbench/review_light.html

# 画图前先检查层级、单位和图型来源
python cherry-pick/scripts/check_plot_spec.py --spec ./plot_spec.json

# 出图后检查绘图代码，并用 pdfCropMargins 裁掉多余白边、同步输出 300 dpi PNG
python cherry-pick/scripts/lint_figure_pdf.py ./figure_1a.pdf --code ./plot_1a.R --trim --sync-png
```

### 3. 用 `bio-code` 检查科研脚本或脚本目录

```bash
# 检查脚本有没有混写多个耗时阶段、混写计算和画图、漏写文件头，或用到 showtext / rainbow 等问题
python bio-code/scripts/audit_bio_script.py ./my_analysis_scripts/ --strict
```

### 4. 用 `plot-agent` 做 PDF 质检并接入 SFL 图库

```bash
# 运行 30 条视觉与文案静态检查
PYTHONPATH=plot-agent/src python -m plotagent.figure_lint --profile journal_final ./figure_1a.pdf ./plot_1a.R

# 无损裁掉四周多余白边并同步输出 300 dpi PNG
PYTHONPATH=plot-agent/src python -m plotagent.trim_whitespace ./figure_1a.pdf --sync-png

# 从上游 openbiox/Bizard 拉取公开案例（可加 --max-items 20 试跑）或整理自己的文件夹
python plot-agent/scripts/sfl_bridge/collect_bizard.py --out-dir ./sfl-staging/bizard --max-items 20
python plot-agent/scripts/sfl_bridge/prepare_local_cases.py --cases-dir ./my_cases --out-dir ./sfl-staging/local
```

### 5. 安装到你的 AI 编程助手

可以直接让 AI 编程助手读取这个仓库完成安装，也可以在装有 Node.js 的环境里用可选的 `npx` 命令一键安装（只有这条安装命令需要 Node.js）：

```bash
npx skills add xiaojinlucky/meta-bio-kit
```

或者直接把 [`cherry-pick/`](./cherry-pick/)、[`bio-code/`](./bio-code/) 和 [`plot-agent/`](./plot-agent/) 三个目录软链、复制到常用工具的技能目录里：

```bash
ln -s "$(pwd)/cherry-pick" ~/.agents/skills/cherry-pick
ln -s "$(pwd)/bio-code" ~/.agents/skills/bio-code
ln -s "$(pwd)/plot-agent" ~/.agents/skills/plot-agent
```

日常对话里可以直接这样调用：

```text
# 用 cherry-pick 梳理文献骨架并按步看图
请用 cherry-pick 帮我梳理这份多阶段单细胞数据的阳性主线：先区分生物学故事文献和数据结构文献，选定 3 篇顶刊核心论文并列出 Fig. A→F 的对应清单。等我确认骨架后，再只跑第 1 步的前 2 张图，并刷新离线审图页面。

# 用 bio-code 拆分分析脚本或整理旧代码
请按 bio-code 规范把这套空间转录组流程拆成两段：第一部分把空间聚类和全量差异检验拆成独立脚本，分别保存完整结果；第二部分读取这些结果整理 plot data，再导出文字可编辑的矢量 PDF；最后把所有顺序步骤写进同一份 Slurm 提交脚本。

# 用 plot-agent 查导出 PDF 或从 SFL 挑模板
请用 plot-agent 检查刚导出的 figure_1a.pdf 和 plot_1a.R 有没有文字重叠、文字压线、非规范 plot legend 文案或多余白边；如果需要重选图型，先从本地 SFL 里按 HMP/DST 大类检索预览再适配。
```

---

## 常见问题与适用范围

### Q1：直接叫 `cherry-pick`，和学术不端里挑结果有什么区别？

区别就在前面提到的三条底线：不改原始数据、不降统计标准、不编造指标。现实里的组学数据很少十全十美。我们是在顶刊验证过的多种合法维度里，找出信号最清楚的一条，再用这一条口径对全数据集做无偏排序。主图里去掉的只是不影响结论的干扰细节，所有样本量、分母和参数依然会如实写进方法区和图注，全程可查。

### Q2：为什么 `bio-code` 要求把「限速计算」和「取数画图」拆得这么彻底？

因为实际做科研时，大约八成的返工都花在改配色、微调展示阈值、改坐标轴标签和调整表格格式这些下游环节上。如果把它们和动辄跑几十分钟的降维整合、拟时序或差异检验混在同一个脚本里，每次改图都要重新跑一遍漫长的计算。把两段彻底分开，而且第一部分只存未截断的完整结果，以后改图就只要几秒钟重跑画图脚本就行。

### Q3：`cherry-pick`、`bio-code` 和 `plot-agent` 各自不管什么？

- **`cherry-pick`** 负责文献参考梳理、分步推进节奏、画图前的层级和单位检查、轻量 PDF 去白边检查，以及离线双栏 HTML 页面生成。它**不负责**代写论文全文、Word 排版导出、合作者加密打包，也不负责只给单张已有图微调字号。
- **`bio-code`** 负责科研分析脚本的线性写法、计算与画图拆分、Positron/RStudio 大纲注释和基础矢量图导出规范。它**不负责**开发大型工程软件或 Web 服务框架，也不负责跨文献梳理主线或写整篇论文。
- **`plot-agent`** 负责与 SFL 图库协同、多面板一致的 Cell 风格视觉基线、具名色板复用、PDF 矢量文字重叠/压线硬检查和无损裁白边。它**不负责**捆绑分发第三方案例原件，也不负责代替你跑上游组学建模或免除人工打开成图检查。

### Q4：`plot-agent` 为什么不直接附带那些现成的画图案例？

作者个人积累的约 200 个案例和外部开源图库各有原作者与独立许可边界（部分案例只适合研究参考、不适合二次打包公开分发）。仓库提供统一的 22 类几何分类体系和导入脚本，你可以自己安全地把公开的 `openbiox/Bizard` 或你个人平时收集的脚本库接进本地 SFL；`plot-agent` 只保留可清晰按 MIT 开源的规范、质检引擎和桥接脚本。

---

## 相关仓库、作者与开源协议

### 与其他公开仓库的分工

- [`xiaojinlucky/skills`](https://github.com/xiaojinlucky/skills)：面向生物医学和生信研究生的通用科研思路技能（选题、开题、文献综合与答辩准备）。
- **`xiaojinlucky/meta-bio-kit`**（本仓库）：用于单细胞和空间组学分析、代码拆分与出图质检的实战工具箱（已开源 `cherry-pick`、`bio-code` 和 `plot-agent`）。
- [`xiaojinlucky/ai-paper-reading`](https://github.com/xiaojinlucky/ai-paper-reading)：用 AI 精读生命科学机制论文的方法、提示词和原文核查案例。

### 作者与交流

- 小红书：**做科研的Meta师兄**（中山大学医学博士，专注单细胞与空间多组学及科研 AI 工具实战）。
- 欢迎在 [Issues](https://github.com/xiaojinlucky/meta-bio-kit/issues) 分享你在生信分析、脚本拆分或审图过程中遇到的真实问题，一起补充自动检查用例。
- 本仓库采用 [MIT License](./LICENSE) 开源。
