# cherry-pick

这是一个面向生物医学和组学数据分析的 Agent Skill（原名 `sci-mainline-workbench`，当前版本 `v3.2.4`）。它把文献参考梳理、按完整 `Figure A → F` 顺序推进、指标与层级一致性检查、分步科研脚本和离线双栏 HTML 审图页面整合在同一个轻量技能包里，方便研究者一步步看图确认，再做视觉精修。

## 解决什么问题

- **离线双栏审图页面，适合组会汇报**：如果本机装了 `answer-me-with-html`（`am.mjs`），页面会自动复用它的纸张/图纸/卡片主题、明暗切换、卡片评论、段落标注和一键汇总回复功能；如果没有 Node.js 或 `am.mjs`，会自动切换为内置的纯 Python 单文件页面。左栏把过程图和论文正图放在同一条顺序流里，统一用中文编号（`图1`、`图1初版`、`参考1`、`参考1-A`），标题控制在 15 字以内，正文按组会习惯分成「分析目的 / 核心发现 / 引出下文 / 结果局限」四段。脚本通过 `card_role` 区分正图与过程图（全标正图时自动报错提醒），每张图下方还配有极简的「图片内容」和「图片意义」（`ppt_content`、`ppt_takeaway`），顶栏支持「正图目录」和「只看正图 / 查看全部」一键切换。
- **沿用核心文献的完整证明顺序**：把选定的核心文献 `Figure A → F` 当成一条完整的筛选和证明链，在自己的数据上尽量完整走完每一步，不要跳过前面的推导只抽后面的单张图拼凑。只有在数据模态或实验条件确实缺失时，才标明原因并用合适的桥接分析替代。
- **检查指标层级与统计单位**：不允许自己编造没有文献依据的综合打分，也不允许把不同的生物学层级（比如一级细胞大类和二级亚类）、不同的统计单位（样本级和细胞级）或不同量纲的数据（表达量和阳性率、绝对比例和归一化得分）硬画在同一根坐标轴上。
- **按优先级选图，并在画图前自动检查**：画图时首选 1:1 复刻核心文献对应 Panel 的图型和分析包原生函数；受数据结构限制复刻不了时，优先选用成熟的发表级图鉴模板，或 `SCOP`、`OmicVerse` 等主分析包自带的可视化函数，不要退化成粗糙的自画图。动笔画图之前可以先跑 `check_plot_spec.py` 核对层级、单位和图型来源，并内置了 18 项常见错误自动检查（`run_regression_checks.py`）。
- **每次只推进一步，把探索和审图分开**：每次只做 1 个逻辑节点（1 到 3 张核心图），等研究者看过图、确认方向没错之后再精修。探索时用学生视角推进，审图时另开独立上下文切换成导师或审稿人视角，避免为了防审稿人而堆砌过度的统计装饰。自带纯 Python 标准库 HTML 构建脚本和 PDF 检查脚本，无需额外配置即可本地运行。

## 目录结构

- `SKILL.md`：四步工作流、核心规范、分步节奏与人工确认节点。
- `references/01-literature-and-roles.md`：两类文献分工、4 项数据结构核对、整套 Figure 推进规则、借鉴/修改/放弃清单与多角色协作说明。
- `references/02-biocode-and-walkthrough.md`：线性科研脚本写法、耗时计算与画图拆分、在合法维度里找清晰信号以及不自造复合指标的边界。
- `references/03-plotagent-cell-rules.md`：展示术语与内部变量分离、指标层级检查、选图优先级以及 7 个维度的审图清单。
- `references/04-human-use-and-html.md`：组会风格文案要求、`workbench.json` 标准格式（兼容旧版 `nodes`/`panels`）和页面验收标准。
- `references/reading-layer-spec.md`：单流排版规范、正图高亮样式、字号层次、无障碍要求与浏览器验收项。
- `references/regression-cases.json`：从真实课题问题整理出来的 18 项自动检查用例。
- `scripts/build_workbench.py`：纯 Python 标准库离线 HTML 构建脚本，支持 `--init`、`--mirror`、兼容旧版 `panels`、自动算 CSP 哈希和扫描内部词泄露。
- `scripts/check_plot_spec.py`、`scripts/run_regression_checks.py`：画图前层级/单位/来源核对脚本，以及 18 项自动回归测试入口。
- `scripts/lint_figure_pdf.py`：轻量 PDF 与绘图代码检查脚本，可检查字号过小、画布超宽、`showtext` 和图底部方法注脚，并支持调用 `pdfCropMargins` 自动去白边。
- `scripts/check_public_config.py`、`scripts/upgrade_workbench_html.py`、`scripts/verify_reading_layer.py`：内嵌配置扫描、旧版工作台原地升级和可选的浏览器交互验收脚本。
- `assets/columns.css`、`assets/columns.js`：离线页面样式表和左右联动交互脚本。

## 安装与快速开始

将 `cherry-pick/` 目录复制或软链到你的 AI 编程助手技能目录（例如 `~/.agents/skills/cherry-pick`）即可使用，无需额外配置 API Key 或外部账号。

在对话里提供你的科学问题、4 项数据结构（数据类型、分组方式、每组样本数、总样本数）和本地数据路径，直接说明要按 `cherry-pick` 梳理分析或整理结果即可。

如果需要手工测试内置的工作台构建脚本：

```bash
python scripts/build_workbench.py --init ./my_workbench
python scripts/build_workbench.py --config ./my_workbench/workbench.json --out ./my_workbench/review.html
python scripts/check_public_config.py ./my_workbench/review.html
```

如果需要单独检查一张导出的论文图 PDF：

```bash
python scripts/lint_figure_pdf.py ./fig1a.pdf --code ./plot_fig1a.R
```

## 依赖与兼容范围

- **必需**：Python `3.10+`。仅靠标准库就能运行 `build_workbench.py`、`check_plot_spec.py`、`run_regression_checks.py`、`check_public_config.py` 和 `upgrade_workbench_html.py`。
- **可选增强**：
  - `Pillow`：只有在使用 `--mirror` 生成小于 `4.8 MiB` 的压缩版 HTML 时才需要。
  - `PyMuPDF`（`pymupdf`）和 `pdfCropMargins`：用来启用 `lint_figure_pdf.py` 的 PDF 矢量文字、字号、底注检测和自动裁切白边（未安装时会自动跳过矢量层，保留代码静态检查）。
  - `playwright` + `axe.min.js`：只有在运行 `verify_reading_layer.py` 做浏览器交互与无障碍验收时才需要。
- **工具兼容**：所有指令和脚本不绑定特定 AI 编程工具，只要支持本地读写和运行命令的主流编程或科研 Agent 都能使用，无需配置私人账号、特定浏览器或远程服务器。

## 数据隐私与适用范围

- 技能内不包含任何密钥、私人路径或外部网络请求；生成的离线 HTML 是单文件，断网时也能直接双击打开。
- 如果需要向外部模型做文献或思路调研，只发送脱敏后的科学问题和数据结构摘要，不外传未发表的原始数据。
- 本技能只负责到生成并验收离线 HTML 审图页面为止；写整篇论文、导 Word 文档和对外加密打包需要另外处理。
