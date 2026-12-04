# 李磊工作线交付索引与完成条件核对

核对日期：2026-12-04（Asia/Shanghai）。开发人员：李磊（lilei）。本次由 AI 对照主分支更新文档，未重新执行软件测试或人工验收。

本索引对应共享软件与李磊工作线，不是正式发布或完整课程包。控件集成、单次评估自动出图、本机双任务原生 GUI 及两段实拍工程验证已有记录。徐文杰的个人 CSRT 实验另见 [PR #6](https://github.com/Miusdy/HTTSIC/pull/6)，不计入李磊的个人实验。M6.4-INDEX 为 DONE；第二台 Windows 验收与李磊个人课程包尚未核实，M6.4 仍为 BLOCKED_EXTERNAL。

## 版本与可追溯性

| 标识 | 实际值及含义 |
|---|---|
| 仓库 | [Miusdy/HTTSIC](https://github.com/Miusdy/HTTSIC) |
| 本次文档核对的代码基线 | [57a3c4f](https://github.com/Miusdy/HTTSIC/commit/57a3c4f21c15bc514e0d959fa981bbfba7c86daf)（合并 PR #6；记录 205 项测试通过） |
| 完整控件与自动出图证据 | [6810a95](https://github.com/Miusdy/HTTSIC/commit/6810a9597f7399baab6b31c86b06e799119a90dd)（11 月 24 日本机 P0 验证） |
| 交付状态 | 本次仅同步文档，未创建正式 release 或 Git tag |
| 当前运行输出 | `interactive_control`，`control_available=true`、`evaluation_eligible=true`；`--eval` 仅限视频且禁用 R。11 月 18 日的 `motion_diagnostic` 为历史范围 |
| 运行版本记录 | [result_io.py](../result_io.py) 保存 Git HEAD 和工作区修改状态；不能只看 HEAD 推断未提交内容 |
| 本机环境 | Windows 11 x64、CPython 3.14.10；精确依赖见 [requirements.txt](../requirements.txt) |

在接收或再次交付源码时，从根目录执行 `git rev-parse HEAD` 和 `git status --short`，同时记录 commit 与本地改动。索引的实际提交可用 `git log -1 --format=fuller -- docs/delivery_index.md` 查询；不预填尚不存在的提交哈希。后续修改业务代码、依赖或组件后，应更新验收证据与本索引，不能沿用旧证据声称新版本已验收。

## 已有文件与用途

以下为实有文件，可直接定位；不是拟建文件清单。

| 交付内容 | 入口 | 范围 |
|---|---|---|
| 唯一跟踪入口、配置与交互主循环 | [main.py](../main.py) | 单输入/单手、ROI、R/Q、动作、控件与结果写出 |
| 双 tracker 与 ROI 校验 | [tracking.py](../tracking.py) | KCF/CSRT 框架均由李磊工作线负责 |
| 动作核心 | [motion.py](../motion.py) | 归一化横移/滑动面积比、EMA、确认、UNKNOWN/LOST/reset |
| 视频输入输出 | [video_io.py](../video_io.py) | 源时间、等比例缩放、编码与实际解码核验 |
| 运行结果 | [result_io.py](../result_io.py) | predictions/events CSV、run.json、视频及异常状态 |
| 独立清洗 | [prepare_data.py](../prepare_data.py) | 人工计划与实际日志分离、原片只读、防覆盖 |
| 数值评估及配对审计 | [evaluate.py](../evaluate.py) | 单次生成 `summary.json` 和两张图；批次汇总与配对审计检查冻结配置、评分集合和划分 |
| 控件、叠加、绘图与采集 | [widgets.py](../widgets.py)、[overlay.py](../overlay.py)、[plots.py](../plots.py)、[record.py](../record.py) | 徐文杰主责组件，已用于共享程序 |
| 默认参数 | [kcf.json](../config/kcf.json)、[csrt.json](../config/csrt.json) | CSRT 默认面积比阈值 `0.05` 来自 PR #6；仓库默认值不替代个人实验冻结配置 |
| 软件验证 | [tests/](../tests/)、[test_pipeline.py](../tests/test_pipeline.py)、[test_widgets.py](../tests/test_widgets.py) | 包含明确标识的合成素材及控件回归 |
| 使用与交接 | [README](../README.md)、[采集指南](collection-guide.md)、[报告模板](report-template.md)、[数据目录说明](../data/README.md) | 现有入口；分工不变 |
| 环境检查 | [check_environment.py](../scripts/check_environment.py) | 规划归属 X，身份范围明确前由 AI 辅助实现，保留历史归属 |
| 协作约定与技术契约 | [AGENTS.md](../AGENTS.md)、[roadmap.md](roadmap.md) | 身份/分工边界及固定接口；旧背景文档不覆盖契约 |
| 状态、环境、验收、贡献 | [progress.md](progress.md)、[environment.md](environment.md)、[acceptance.md](acceptance.md)、[contributions.md](contributions.md) | 区分实际软件实现、工具验证、学生本人验收 |

运行前按 environment.md 选择该机器已有 base 解释器，使用其 `-m pip`；本机可点源 `.local/use-environment.ps1`。四个已有 CLI 的 `--help` 已在 M6.2 验证。实际操作以 README 和采集指南为准。

## 验收证据索引

| 当前相关证据 | 实际结论 | 记录 |
|---|---|---|
| 11 月 24 日 P0 本机验证 | KCF/CSRT 原生操作、评估出图、两段工程短片；无人工真值或正式准确率 | [验收记录](acceptance.md)，原始证据 `.local/p0-20261124/` |
| PR #6 合并验证 | 205 项单元测试、依赖与双 tracker API 检查通过；本次文档更新未重跑 | [合并提交](https://github.com/Miusdy/HTTSIC/commit/57a3c4f21c15bc514e0d959fa981bbfba7c86daf) |
| 徐文杰个人 CSRT 实验 | 七段冻结测试；整体指标有所改善，简单场景退化 | [PR #6](https://github.com/Miusdy/HTTSIC/pull/6)，不计入李磊个人课程包 |

### 11 月 18 日诊断阶段历史证据

| 证据 | 实际结论 | 保存位置（相对仓库根目录，不随 Git 分发） |
|---|---|---|
| M6.2 软件测试 | 87 项通过；仅当时软件/合成素材范围 | `.local/m62-20261118/unittest.txt` |
| 环境、编码、摄像头探测 | 双 tracker、双编码各 12 帧读回、绘图；摄像头 5 帧读取 | `.local/m62-20261118/environment.json` |
| KCF 原生 R 确认/取消、Q | 455 行预测 / 455 帧解码，重选后 UNKNOWN | `.local/m62-20261118/gui-kcf/` |
| CSRT 原生 R 确认/取消、Q | 443 行预测 / 443 帧解码；共享框架验证 | `.local/m62-20261118/gui-csrt/` |
| 首次取消 | 0 帧、interrupted/roi_cancelled | `.local/m62-20261118/gui-first-cancel/` |
| GUI 输出核对 | 事件、连续索引、源时间及重新预热一致 | `.local/m62-20261118/gui-output-check.json` |
| M6.4 文件与索引检查 | 实有文件、相对链接、版本、缺件、忽略规则及文件 SHA-256 | `.local/m64-20261118/inventory.json` |

以上 GUI 操作为 Codex 使用 Computer Use 实际执行，不是学生独立验收。合成纹理的跟踪、面积变化或动作输出不能证明真实手部效果。接收方从 Git 克隆后不会获得 `.local` 的原始证据；可先阅读 acceptance.md 的汇总，再依 environment.md 独立复验。证据对外提供前应单独检查个人路径与素材，不自动上传本机日志。

## roadmap 8.1 软件交付条件逐项核对

| 条件 | 状态 | 结论与后续责任 |
|---|---|---|
| 所有必做源码和配置、CLI help | DONE | 两条完整交互路径及其组件已入库；已有 CLI help 检查记录 |
| 精确依赖、Windows 环境记录、README、roadmap | BLOCKED_EXTERNAL | 文档与依赖文件已入库，本机环境有记录；第二台证据仍待提供 |
| 模板、自动测试、合成数据生成逻辑 | BLOCKED_EXTERNAL | 报告模板、采集指南及回归测试已入库；主分支没有 `docs/templates/` 独立 CSV 模板目录，若交付要求独立文件仍须确认 |
| 含日期、系统、命令、结果和缺项的验收记录 | DONE | acceptance.md 当前实机表齐全；记录齐全不等于所有验收通过 |
| 进度状态真实，无伪实现或未解释占位 | DONE | 现有验证范围与外部阻塞已列出；本轮核对文档/文件状态，不宣称穷尽式代码正确性证明 |
| Git 排除个人环境、素材、结果与交付包；身份真实 | DONE | 核对跟踪文件及忽略规则；使用既有李磊身份，不改写历史作者；绝对路径不写入业务代码 |

本表仅核对仓库文件与已有证据，不等同于完整软件交付验收。

## roadmap 8.2 李磊个人课程包逐项核对

11 月 18 日记录指向被 Git 忽略的 `deliverables/lilei/submission_index.md`。11 月 24 日又记录了两段本机实拍、清洗日志和工程运行；这些材料不入库，也不等于完整课程数据。本次未检查本地个人目录，以下保留尚未核实的交付条件。

| 课程包项 | 状态 | 缺项与验收条件 |
|---|---|---|
| submission_index.md | DONE | 历史记录已建立个人索引，本次未复核本地现状；不代表完整提交包 |
| raw/ | BLOCKED_EXTERNAL | 本人 12 段实拍、独立来源，不能用 synthetic 替代 |
| clean/ | BLOCKED_EXTERNAL | 原片就绪后按本人质量理由清洗，并保留对应关系 |
| annotations/ | BLOCKED_EXTERNAL | 全片动作区间及抽查框需人工标注 |
| manifest.csv、cleaning_plan.csv、cleaning_log.csv | BLOCKED_EXTERNAL | 两段工程素材已有相关记录；待核实覆盖完整课程数据的采集、计划与日志 |
| experiments/ | BLOCKED_EXTERNAL | 本人 7 个测试视频 × baseline/improved 共 14 次完整正式运行 |
| aggregate/ | BLOCKED_EXTERNAL | 可复算汇总及配对审计需真实合格结果 |
| report.md | BLOCKED_EXTERNAL | 需真实数据、参数/指标、至少两个真实失败案例、局限、贡献与 AI 辅助说明 |
| demo.mp4 | BLOCKED_EXTERNAL | 约 1～2 分钟本人课题演示，不能以本机 synthetic 验收录像代替 |

徐文杰的个人包不在本工作线交付范围，不生成或核定其个人素材、报告与实验。

## roadmap 8.3 功能门槛与 M6 完成条件

| 门槛 | 状态 | 实际边界 |
|---|---|---|
| 两种任务能运行 | DONE | 本机已运行 KCF 滑块与 CSRT 圆的完整交互 |
| 数据来源独立、清洗可追溯 | BLOCKED_EXTERNAL | 两段工程素材有清洗记录，完整个人数据链待核实 |
| 失败帧不误控 | DONE | 本机 GUI 已检查 STILL/UNKNOWN 冻结和重选后状态；LOST 冻结由自动回归覆盖 |
| 结果可复算 | BLOCKED_EXTERNAL | 数值评估与配对审计已通过合成测试；李磊的正式结果待核实 |
| Windows 验证有证据 | BLOCKED_EXTERNAL | 本机完整控件验证有记录；第二台 Windows 待提供独立证据 |

简单背景准确率 ≥85%、各类召回 ≥75%、IoU≥0.5 比例 ≥80%、640 宽算法 FPS≥15 是建议实验目标，不是达标结论。李磊的两段工程验证没有真值；徐文杰独立的 CSRT 结果以 PR #6 为准。

M6.1 的 README、采集指南和报告模板已入库；M6.2 本机验证有记录，第二台待独立复验；M6.3 个人课程包待核实。M6.4-INDEX 已完成，最终验收仍为 BLOCKED_EXTERNAL。补齐第二台报告与个人数据、正式运行及配对审计、报告和演示后，再更新交付版本与状态。
