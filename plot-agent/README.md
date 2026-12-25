# PlotAgent

`PlotAgent` 是配套开源本地图库 [Scientific Figure Library（SFL）](https://github.com/xuzhougeng/ScientificFigureLibrary) 的科研出图规范与确定性 PDF 质检工具，包含视觉规范、色板注册表、`plotagent.figure_lint` 矢量检查器、`plotagent.trim_whitespace` 无损去白边工具，以及把外部与个人绘图案例批量导入 SFL 的桥接脚本。

## 为什么留着 `PlotAgent` 这个名字

以前做图时，所有模板代码、参考图片和检查规则都塞在同一个仓库里，体积越滚越大。后来我把具体的图例代码全部剥离出去，统一放进本地部署的 **Scientific Figure Library（SFL）** 里做检索和版本管理。

图例走掉之后，留在 `PlotAgent` 里的主要是规范约束和确定性脚本检查。我还是保留了 `PlotAgent` 这个名字，原因很直接：想让它和 SFL 形成配套协同——**SFL 负责管图库、挑图例、看预览，PlotAgent 负责定视觉标准、查 PDF 矢量层碰撞与字体合规、并裁掉多余白边**。

我自己日常用的本地 SFL 库里，除了接入开源项目 [openbiox/Bizard](https://github.com/openbiox/Bizard) 的上千个公开可视化案例之外，还收进了自己几年科研和学习生涯收集整理的大约 200 个常用绘图案例。出于对原作者版权的尊重，这个公开仓库不直接分发任何第三方案例原件或原始教程文件；相对地，我把整理沉淀出来的 **22 类几何图型分类体系、检索词表、生态接入指南，以及去除了个人路径、清洗后的 Bizard 拉取与个人案例批量导入脚本** 完整开源出来。读者装好 SFL 后，可以顺着同一套脚本把 `openbiox/Bizard` 和自己电脑里攒下的 R/Python 脚本库接进去。

如果暂时不想装 SFL 也没关系，`plot-agent` 单独拿来当「科研视觉规范 + PDF 矢量质检 + 无损裁白边」命令行工具也能直接工作。

## 包含哪些核心能力

- **画图前 `plotdata` 顶刊口径审计、原型锚定双轴一致性硬规、Cell 7 维双轮视觉精修与真实发表文献防空中楼阁协议**：明确区分上游统计与下游呈现边界，写入「横向对标文献原图 + 纵向锁定唯一真实原型（`SUITE_VISUAL_ANCHOR_REGISTRY.tsv` + 单一辅助绘图函数，禁止盲目拼合旧草稿或主观改款）」的 5 类常驻图型家族规范（含连续顺序色阶语义分离与 SFL MCP 实测检索避坑）及单主估计值反过度防御森林图规范，附真实出版 PDF 栅格陷阱提示、三类可视化参考桶、先查索引过滤 Top 3–5 篇再按需渲染 `160 dpi` 原页快照模板与可复用的双轮盲审台账规范。
- **确定性 PDF 与源码静态检查（`plotagent.figure_lint`）**：不依赖大模型看图碰运气，直接读取 PDF 矢量对象、坐标变换和栅格像素，核实文字彼此是否重叠、标签是否压到坐标轴或数据线、字号是否越界、是否用了无衬线字体、文字层有没有被 `showtext` 破坏、是否出现汇报句式主标题（`no_report_style_main_title` / `code_no_report_style_main_title`）、是否在同一森林图画布叠加未校正与校正双口径估计（`no_defensive_dual_raw_adjusted_forest` / `code_no_defensive_dual_raw_adjusted_forest`）、图内 `plot legend` 有没有混入原始库前缀（`HALLMARK_*`/`GOBP_*`/`KEGG_*`）、后端 `snake_case` 字段、软件名占轴、脚本拼接串或内部缩写、画布底边有没有残留方法注脚，以及四周白边是否超宽（单侧超过 10% 或总外围空白超过 22% 即报错阻断）。
- **无损裁切多余白边（`plotagent.trim_whitespace`）**：先收紧脚本边距，再调用 `pdfCropMargins`（或 `PyMuPDF` 回退路线）紧裁 PDF 页面裁切框（`MediaBox`/`CropBox`），保留可编辑文字层和 4 pt 均匀留白，可选同步输出 300 dpi 预览 PNG。
- **8 套开源候选色板与结构化规格表**：`palette_registry.py` 收录 `crameri`、`scico`、`cmocean`、`scicomap`、`viridis`、`colorspace_hcl`、`okabe_ito` 与 `paul_tol`，覆盖定性、顺序、发散等常用科研色带。
- **22 类几何分类体系与 SFL 桥接脚本（`scripts/sfl_bridge/`）**：提供 `collect_bizard.py`（从上游公开仓库拉取 `openbiox/Bizard` 目录、图片与 `.qmd` 教程）、`prepare_local_cases.py`（将你本地文件夹按 22 类几何体系打包成清单与检索表）以及 `publish_to_sfl.mjs`（先在隔离沙箱演练、再安全写入本地 SFL 库，重复运行不会产生重复条目）。

## 安装与环境依赖

本模块支持 **Windows**、**macOS** 和 **Linux**，无需配置 API Key 或外部账号，核心逻辑均在本地运行。

### 1. 安装 Skill 到你的 AI 编程助手

可以直接把仓库地址 `https://github.com/xiaojinlucky/meta-bio-kit` 交给常用的 AI 编程助手读取并完成安装，或者用 `npx` 一键安装：

```bash
npx skills add xiaojinlucky/meta-bio-kit --skill plot-agent
```

也可以将本目录链接或复制到你的技能目录中。

### 2. 运行 Python 检查器与桥接脚本所需依赖

- **桥接与基础清单生成（零第三方依赖）**：Python `3.10+`（`collect_bizard.py` 与 `prepare_local_cases.py` 仅用标准库）、Node.js `18+`（`publish_to_sfl.mjs` 仅用标准库，可选配本地安装的 [SFL](https://github.com/xuzhougeng/ScientificFigureLibrary)）。
- **PDF 质检与无损裁白边（按需在自己的环境中安装）**：

```bash
cd meta-bio-kit/plot-agent

# 仅需源码规则检查与色板查询（MIT / BSD 依赖）
pip install -e .

# 需要对导出 PDF 做矢量碰撞与尺寸白边检查时安装
pip install PyYAML "PyMuPDF>=1.24,<2" pdfCropMargins Pillow pytest
```

> 第三方许可提示：`PyMuPDF` 采用 GNU AGPL-3.0 / 商业双许可，`pdfCropMargins` 采用 GNU GPL-3.0。两者均由使用者自行按需安装到个人运行环境中，本仓库仅按 MIT 协议开源自有源码与规范，不捆绑也不重授权外部依赖，详见 `THIRD_PARTY_NOTICES.txt`。

## 常用操作与规则维护

### 检查导出 PDF 和绘图代码

```bash
# 运行科研图检查（打印 JSON 报告，出现字号越界、文字重叠等硬性阻断项时返回非零退出码）
PYTHONPATH=src python -m plotagent.figure_lint --profile journal_final ./my_panel.pdf ./plot_panel.R

# 无损裁掉多余白边并同步渲染 300 dpi PNG，随后重检一遍
PYTHONPATH=src python -m plotagent.trim_whitespace ./my_panel.pdf --sync-png
PYTHONPATH=src python -m plotagent.figure_lint --profile journal_final ./my_panel.pdf ./plot_panel.R
```

也可以切换 `--profile presentation` 按幻灯片汇报尺度（普通文字 14–20 pt，核心正文 >= 16 pt）做验收。

### 接入开源 Bizard 与你自己的本地案例

详细步骤见 [SFL 与 Bizard 生态接入指南](references/sfl-ecosystem-guide.md)，常用 3 条命令即可跑通：

```bash
# 拉取上游 Bizard（可先加 --max-items 20 试跑）
python scripts/sfl_bridge/collect_bizard.py --out-dir ./staging/bizard --max-items 20

# 整理自己收藏的绘图文件夹（支持 简目录+meta.json 与 resource_card.json 两种结构）
python scripts/sfl_bridge/prepare_local_cases.py --cases-dir ./my_cases --out-dir ./staging/local

# 先用 preflight 隔离测试，再正式导入本地 SFL（需设置 SFL_MCP_ENTRY 或传入 --sfl-entry）
node scripts/sfl_bridge/publish_to_sfl.mjs --candidates ./staging/bizard/bizard-candidates.json --mode preflight
```

### 运行全部自检测试

```bash
PYTHONPATH=src pytest tests -q
```

### 想改一条规则去哪里找

- 改动画图前 `plotdata` 顶刊口径审计、双轮盲审台账与纯 `Arial` 上下标 / `CairoPDF` 物理线宽铁律：看 `references/plotdata-and-visual-audit.md`。
- 改动真实已发表文献对标协议、防空中楼阁门禁与原页快照模板：看 `references/real-paper-benchmarks.md`。
- 改动主标题取舍、数据格式化→顶刊展示文字字典与反“草台班子”自定义词规范：看 `references/display-text-lexicon.md`。
- 改动期刊字体、配色体系、不同图型表达规则或修图禁区：看 `references/cell-figure-guidelines.md`。
- 改动物理尺寸、PPT 字号或画布拦截例句：看 `references/content-layout-and-guides.md`，同步检查 `src/plotagent/data/visual_rulebook.json`。
- 调整机器检查阈值或屏蔽正则：看 `src/plotagent/figure_lint.py` 并在 `tests/` 下补充负向测试。
- 调整 22 类几何图型或中文映射词：看 `references/figure-taxonomy-22.md` 和 `scripts/sfl_bridge/prepare_local_cases.py` 中的 `FAMILY_META`。

## 适用范围与版权边界

- **管什么**：视觉规范、具名颜色管理、22 类几何图型检索口径、SFL/Bizard 导入桥接脚本，以及导出图与源码的静态检查和裁白边。
- **不管什么**：不代跑上游生物信息统计建模，不自动捏造显著性检验，不依靠多模态大模型代替人眼审阅科学语义，也不替代 [cherry-pick](../cherry-pick/) 的多篇文献主线规划或 [bio-code](../bio-code/) 的长脚本阶段拆分。
- **隐私与版权边界**：所有导出的 SFL 候选清单默认标为 `local_only`；仓库自身不含任何未发表实验数据或第三方案例原件。技术检查通过只代表格式、字号、碰撞与白边达标，交付前仍需研究者亲自打开 PNG/PDF 核实生物学含义。
