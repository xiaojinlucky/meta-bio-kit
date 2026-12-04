# cherry-pick

面向生物医学与组学数据分析的阳性主线筛选与增量审阅工作台（原名 `sci-mainline-workbench`，v3.2）。它将文献骨架定调、整套 Figure 纵向承接、指标层级一致性约束、三层有序可视化降级梯队、线性拆分脚本与基于 `answer-me-with-html` 原生底盘的单一连续流离线 HTML 审阅工作台整合为单一轻量技能包。

## 解决什么问题

- **原生评论/标注/回复底盘 + 组会汇报口吻 + 极简 PPT 双句**：默认复用 `answer-me-with-html`（`am.mjs`）原生纸张/图纸/卡片主题、明暗模式、卡片级评论、段落级标注与一键汇总回复（缺少 Node.js 或 `am.mjs` 时自动降级为内置纯 Python 外壳）。左栏彻底取消双视图割裂，使用直观中文编号（`图1`/`图1初版`、`参考1`/`参考1-A`）、≤ 15 字短标题与科研组会汇报口吻（「分析目的 / 核心发现 / 引出下文 / 结果局限」），通过显式 `card_role` 与全正图误标护栏稳定区分「★ 正图」与「过程图」，每张图卡标题下方内置极简一句话「图片内容」与「图片意义」（`ppt_content` / `ppt_takeaway`），顶栏配「正图目录」与「只看正图 / 查看全部」一键过滤开关。
- **核心参考文献整套 Figure 纵向完整承接**：把核心骨架论文的 `Figure A → F` 视为自成体系的纵向筛选与证明链，默认按完整链条在自有数据上承接分析与出图，杜绝跳过上游推导只抽孤立 D/F 拼凑；仅在真实缺失对应模态/实验条件时显式标注原因与替代桥接。
- **指标与统计层级一致性硬约束**：禁止自造无文献背书的复合指标或综合评分，禁止将不同生物学层级（如一级大类 vs 二级亚类）、不同统计单位（样本级 vs 细胞级）或不同量纲（表达量 vs 阳性率、绝对比例 vs 归一化得分）强行混画在同一张图里。
- **可视化三层有序降级梯队与前置核对**：首选 1:1 复刻核心文献对应 Panel 的图型、布局与分析包原生函数（Tier 1）；受数据结构或包限制无法复刻时，同等优先从 SFL 统一发表级图鉴索引库，或从 SCOP / OmicVerse 等主分析包自带的配套可视化体系选型适配（Tier 2）；严禁直接退化成自由发挥的粗糙自定义画图。动笔画图前支持用 `check_plot_spec.py` 核对层级、单位与视觉来源，并内置 16 道历史翻车回归考题（`run_regression_checks.py`）。
- **小步推进、角色隔离与零重依赖**：每次只推进 1 个逻辑节点（1–3 张核心图）并经人类拍板门禁确认逻辑不跑偏后再精修；探索期（学生视角）与收敛期（独立上下文导师/审稿人视角）隔离，反过度统计防御；内置纯 Python 标准库 HTML 构建器与轻量 PDF 质检器，宿主中立、开箱即用。

## 目录结构

- `SKILL.md`：四阶段骨架、全阶段核心纪律、按逻辑节点增量循环与两处人类拍板门禁。
- `references/01-literature-and-roles.md`：两层文献架构、4 项数据结构硬筛、整套 Figure 纵向承接规则、借/改/弃矩阵与三档多角色协作协议。
- `references/02-biocode-and-walkthrough.md`：线性研究脚本规范、限速计算与绘图分离、同层级多合法维度探阳性与反自造复合指标边界。
- `references/03-plotagent-cell-rules.md`：前后端分离与指标层级红线、可视化三层有序降级梯队（Tier 1/2 与硬红线）、出版级基线与 7 维审图清单。
- `references/04-human-use-and-html.md`：人类可读文案规范、单一连续流 `workbench.json` 标准结构（含旧版 `nodes`/`panels` 平滑融合）与交付验收。
- `references/reading-layer-spec.md`：单一连续流阅读层排版、终图高亮规范、字号阶梯、无障碍与浏览器门禁规范。
- `references/regression-cases.json`：基于真实课题纠偏沉淀的 16 道历史翻车固定回归考题。
- `scripts/build_workbench.py`：纯 Python 标准库单一连续流离线 HTML 构建器（支持 `--init`、`--mirror`、自动融合历史 `panels`、CSP 哈希计算与后端词泄露拦截）。
- `scripts/check_plot_spec.py`、`scripts/run_regression_checks.py`：纯 Python 标准库画图前层级/单位/视觉来源前置核对器与 16 道历史翻车自动回归测试脚本。
- `scripts/lint_figure_pdf.py`：轻量级 PDF 矢量与绘图脚本质检器（拦截字号过小、画布超宽、showtext 与画布底部方法注脚文字）。
- `scripts/check_public_config.py`、`scripts/upgrade_workbench_html.py`、`scripts/verify_reading_layer.py`：内嵌配置校验、旧版工作台原地阅读层升级与可选浏览器交互验收脚本。
- `assets/columns.css`、`assets/columns.js`：离线单一连续流样式与左右联动交互脚本（兼容旧版 HTML 运行时融合）。

## 快速开始

在已安装本技能的 Agent 会话中，提供你的科学问题、4 项数据结构（数据类型、分组方式、组内样本数、总样本数）与当前数据路径，直接说明需要按 `cherry-pick` 开展分析或组织结果。

如需手工测试内置工作台构建器：

```bash
python scripts/build_workbench.py --init ./my_workbench
python scripts/build_workbench.py --config ./my_workbench/workbench.json --out ./my_workbench/review.html
python scripts/check_public_config.py ./my_workbench/review.html
```

如需单独检查一张导出的论文图 PDF：

```bash
python scripts/lint_figure_pdf.py ./fig1a.pdf --code ./plot_fig1a.R
```

## 依赖与兼容范围

- **必选**：Python 3.10+（仅标准库即可运行 `build_workbench.py`、`check_public_config.py` 与 `upgrade_workbench_html.py`）。
- **可选增强**：
  - `Pillow`：仅在使用 `--mirror` 生成 `< 4.8 MiB` JPEG 压缩镜像时需要；
  - `PyMuPDF`（`pymupdf`）：启用 `lint_figure_pdf.py` 的 PDF 矢量文字、字号与画布底部注脚检测（未安装时优雅跳过矢量层，保留源码检查与人工读图提示）；
  - `playwright` + `axe.min.js`：仅在运行 `verify_reading_layer.py` 做浏览器交互与无障碍门禁时需要。
- **宿主兼容**：全部指令与脚本均宿主中立，适用于支持本地文件与脚本执行的任意主流编程或科研 Agent，无需配置私人账号、特定浏览器或远程服务器。

## 数据与范围边界

- 技能内不包含任何密钥、私人路径或外部网络请求；生成的离线 HTML 单文件自包含，可离线双击打开。
- 向外部模型发出的调研请求只包含脱敏后的科学问题与数据结构摘要，不外传未发表原始数据。
- 技能交付止步于生成并验收离线 HTML 审阅工作台；论文撰写、Word 导出与对外压缩打包需另行处理。
