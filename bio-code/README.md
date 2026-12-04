# bio-code

面向生物信息学与科研数据分析的脚本编写、整理与轻量出图 Agent Skill。它把代码组织成研究者自上而下可顺读、参数贴近调用处、限速计算与绘图严格拆分的线性研究脚本，帮助你在不引入冗余软件工程框架的前提下快速迭代分析与图表。

## 解决什么问题

- **两段式拆步降重跑成本**：将第一部分（按各限速步骤分别落盘完整原始对象与全量统计表）和第二部分（从检查点提取目标内容、整理格式化 `plot data` 并绘制保存）彻底分开，调整筛选展示口径或排版格式时直接重跑下游出图，免于重算上游高耗时任务。
- **代码可读、改得动、可复查**：采用接近 Stata do-file 的线性命令式风格，简单读写与表格操作保持紧凑单行，步骤用 Positron / RStudio 可识别大纲分段，并在关键节点就地打印维度和分组计数。
- **既有长脚本无损梳理**：在不改变原统计方法、过滤条件和输出口径的前提下，补充步骤大纲、中文意图注释与留白。
- **开箱即用的科研出图默认**：将内部状态变量与画布视觉表达彻底隔离，内置可编辑矢量 PDF（Matplotlib `pdf.fonttype = 42` 与 R `cairo_pdf`）模板，并支持通过 `pdfCropMargins` 无损裁掉多余白边。

## 目录结构

```text
bio-code/
├── README.md                              # 本说明文档
├── SKILL.md                               # 跨宿主技能入口、模式路由与核心纪律
├── references/
│   ├── linear-scripting-guide.md          # 线性命令式风格、分步编排与无损整理规范
│   ├── scientific-plot-basics.md          # 科学表达分离、具名配色与 R/Python 导出模板
│   └── examples-before-after.md           # R/Seurat 与 Python/Scanpy 合成场景正反例
├── scripts/
│   └── audit_bio_script.py                # 零外部依赖科研脚本静态检查器（支持 R/Py/Rmd/qmd/Slurm）
└── tests/
    └── test_audit_bio_script.py           # 审计器单元测试与文本边界守卫
```

## 安装与快速上手

### 1. 让 AI Agent 安装

直接将公开仓库交给你的编程或科研助手执行安装：

> 请帮我从 `https://github.com/xiaojinlucky/meta-bio-kit` 安装 `bio-code` Skill，安装后检查并运行其脚本自检命令确认可用。

### 2. 使用命令安装或手动安装

如果环境中已启用 Node.js，可使用社区命令行工具安装（注：Node.js 仅用于该可选安装命令，Skill 本身运行时不依赖 Node.js）：

```bash
npx skills add xiaojinlucky/meta-bio-kit
```

也可以将克隆后的 `bio-code/` 目录复制或软链到常用 Agent 工具的技能目录（例如 `~/.agents/skills/bio-code`）。

### 3. 配置要求

- **无需额外配置**：不依赖任何 API Key、账号登录或云端服务。

## 使用方法与触发示例

安装后在日常分析对话中直接描述任务即可触发：

- **新写分析流程**：`按 bio-code 风格帮我写一套单细胞分析脚本，把 Harmony 整合、差异基因计算和下游点图拆成独立脚本，并给出合并在单个 Slurm 作业里的提交脚本。`
- **整理旧长脚本**：`帮我整理这份 400 行的分析脚本，加上 Positron 可识别的步骤大纲和中文参数注释，但不要改动任何过滤阈值和统计逻辑。`
- **重做可视化与导出**：`读取我已经跑好的差异基因结果表重新画一张火山图，保留可编辑 Arial 文字导出矢量 PDF。`

### 独立运行静态检查器

你可以直接对单份分析脚本或整个 `scripts/` 目录运行内置检查工具：

```bash
python bio-code/scripts/audit_bio_script.py ./my_analysis/ --strict
```

## 运行环境与兼容范围

- **必需依赖**：Python `3.10+`（全部脚本检查器仅使用标准库，支持 Windows、macOS 与 Linux，宿主中立）。
- **分析与绘图示例适用环境**：R（`Seurat`、`ggplot2`）或 Python（`scanpy`、`pandas`、`matplotlib`）。
- **可选增强**：如需在导出后自动裁切 PDF 多余白边，可额外安装开源 CLI `pdfCropMargins`（`pip install pdfCropMargins`）。

## 适用边界、数据隐私与测试

- **能力边界与相邻工具分工**：`bio-code` 专注单份与多步科研分析代码的写法规范、计算/绘图拆分与轻量矢量出图检查；若你需要锁定约 3 篇顶刊骨架、按逻辑节点控制探索节奏并生成双栏离线 HTML 审阅工作台，请使用同工具箱的 `cherry-pick`；本技能不用于开发大型软件工程框架或代写论文正文。
- **数据与隐私**：本技能完全本地运行，不包含密钥或网络请求，不外传研究数据与源码。
- **运行回归测试**：
  ```bash
  python -m unittest discover -s bio-code/tests -v
  ```
