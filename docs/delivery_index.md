# 李磊工作线交付索引与完成条件核对

核对日期：2026-11-18（Asia/Shanghai）。开发人员：李磊（lilei）。整理及核验：Codex 辅助；未记录学生本人逐项验收。

本索引对应当前诊断软件成果，不是完整产品发布或课程提交包。李磊的跟踪、动作、存储、清洗、数值评估与自动审计核心已实现；完整控件集成、真实实验与第二台 Windows 验收尚未完成。M6.4-INDEX 为 DONE，最终交付 M6.4 为 BLOCKED_EXTERNAL。

## 版本与可追溯性

| 标识 | 实际值及含义 |
|---|---|
| 仓库 | [Miusdy/HTTSIC](https://github.com/Miusdy/HTTSIC) |
| 本轮开始时的已提交基线 | `bc87767b96f7c4317b4f143772fc8a742a0c3218`（含 M6.2 记录） |
| 最近一次业务代码变更 | `f9cd3305264ffdfbfcb74f0685a2fcb87b063052`（M2.3 重选框核心） |
| 交付状态 | 本轮仅整理索引与记录，未创建正式 release 或 Git tag；提交前的新增文档不属于上述基线 |
| 当前运行输出 | `motion_diagnostic`，`control_available=false`、`evaluation_eligible=false`，`--eval` 被拒绝 |
| 运行版本记录 | [result_io.py](../result_io.py) 保存 Git HEAD 和工作区修改状态；不能只看 HEAD 推断未提交内容 |
| 本机环境 | Windows 11 x64、CPython 3.14.10；精确依赖见 [requirements.txt](../requirements.txt) |

在接收或再次交付源码时，从根目录执行 `git rev-parse HEAD` 和 `git status --short`，同时记录 commit 与本地改动。索引的实际提交可用 `git log -1 --format=fuller -- docs/delivery_index.md` 查询；不预填尚不存在的提交哈希。后续修改业务代码、依赖或组件后，应更新验收证据与本索引，不能沿用旧证据声称新版本已验收。

## 已有文件与用途

以下为实有文件，可直接定位；不是拟建文件清单。

| 交付内容 | 入口 | 范围 |
|---|---|---|
| 唯一跟踪入口、配置与诊断主循环 | [main.py](../main.py) | 单输入/单手、ROI、R/Q、动作与结果接入；未接控件 |
| 双 tracker 与 ROI 校验 | [tracking.py](../tracking.py) | KCF/CSRT 框架均由李磊工作线负责 |
| 动作核心 | [motion.py](../motion.py) | 归一化横移/滑动面积比、EMA、确认、UNKNOWN/LOST/reset |
| 视频输入输出 | [video_io.py](../video_io.py) | 源时间、等比例缩放、编码与实际解码核验 |
| 运行结果 | [result_io.py](../result_io.py) | predictions/events CSV、run.json、视频及异常状态 |
| 独立清洗 | [prepare_data.py](../prepare_data.py) | 人工计划与实际日志分离、原片只读、防覆盖 |
| 数值评估及配对审计 | [evaluate.py](../evaluate.py) | 指标、汇总、冻结配置/评分集合与划分检查；拒绝诊断运行 |
| 默认参数 | [kcf.json](../config/kcf.json)、[csrt.json](../config/csrt.json) | 开发默认值，不是经实拍调参冻结的个人配置 |
| 软件验证 | [test_motion.py](../tests/test_motion.py)、[test_pipeline.py](../tests/test_pipeline.py)、[test_result_io.py](../tests/test_result_io.py)、[test_prepare_data.py](../tests/test_prepare_data.py)、[test_evaluate.py](../tests/test_evaluate.py) | 87 项测试；pipeline 含明确标识的 synthetic 生成逻辑 |
| 环境检查 | [check_environment.py](../scripts/check_environment.py) | 规划归属 X，身份范围明确前由 AI 辅助实现，保留历史归属 |
| 协作约定与技术契约 | [AGENTS.md](../AGENTS.md)、[roadmap.md](roadmap.md) | 身份/分工边界及固定接口；旧背景文档不覆盖契约 |
| 状态、环境、验收、贡献 | [progress.md](progress.md)、[environment.md](environment.md)、[acceptance.md](acceptance.md)、[contributions.md](contributions.md) | 区分实际软件实现、工具验证、学生本人验收 |

运行前按 environment.md 选择该机器已有 base 解释器，使用其 `-m pip`；本机可点源 `.local/use-environment.ps1`。四个已有 CLI 的 `--help` 已在 M6.2 验证。本索引不替代尚未完成的 X 主责 README 或采集指南。

## 验收证据索引

| 证据 | 实际结论 | 保存位置（相对仓库根目录，不随 Git 分发） |
|---|---|---|
| M6.2 软件测试 | 87 项通过；仅当前软件/synthetic 范围 | `.local/m62-20261118/unittest.txt` |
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
| 所有必做源码和配置、CLI help | BLOCKED_EXTERNAL | 已有 L 核心和四个 CLI；X 的 widgets.py、overlay.py、plots.py、record.py 缺失，完整集成未完成 |
| 精确依赖、Windows 环境记录、README、roadmap | BLOCKED_EXTERNAL | requirements/环境/roadmap 已有；X 的 README.md 缺失，第二台证据待提供 |
| 模板、自动测试、synthetic 生成逻辑 | BLOCKED_EXTERNAL | 五份测试及生成逻辑已有；X 的 tests/test_widgets.py、docs/templates 下 manifest/cleaning_plan/labels/bbox_gt CSV 与 report_template.md 缺失 |
| 含日期、系统、命令、结果和缺项的验收记录 | DONE | acceptance.md 当前实机表齐全；记录齐全不等于所有验收通过 |
| 进度状态真实，无伪实现或未解释占位 | DONE | 诊断限制与外部阻塞已列出；本轮核对文档/文件状态，不宣称穷尽式代码正确性证明 |
| Git 排除个人环境、素材、结果与交付包；身份真实 | DONE | 核对跟踪文件及忽略规则；使用既有李磊身份，不改写历史作者；绝对路径不写入业务代码 |

另缺 X 主责 `docs/data_collection.md`、`data/README.md`，属于采集/导入交接；本工作线不接管。源码集合尚不满足完整软件交付条件。

## roadmap 8.2 李磊个人课程包逐项核对

个人索引现存于被忽略的 `deliverables/lilei/submission_index.md`。它指向当前仓库和以下缺件清单，不表示已打包素材或已完成报告。当前 `data/lilei`、`results/lilei` 均不存在；本轮不创建空素材、假标签或实验目录。

| 课程包项 | 状态 | 缺项与验收条件 |
|---|---|---|
| submission_index.md | DONE | 仅当前状态索引；源码仍在仓库，未复制进独立完整提交包 |
| raw/ | BLOCKED_EXTERNAL | 本人 12 段实拍、独立来源，不能用 synthetic 替代 |
| clean/ | BLOCKED_EXTERNAL | 原片就绪后按本人质量理由清洗，并保留对应关系 |
| annotations/ | BLOCKED_EXTERNAL | 全片动作区间及抽查框需人工标注 |
| manifest.csv、cleaning_plan.csv、cleaning_log.csv | BLOCKED_EXTERNAL | 本人采集信息、人工计划和实际程序日志均未产生 |
| experiments/ | BLOCKED_EXTERNAL | 本人 7 个测试视频 × baseline/improved 共 14 次完整正式运行 |
| aggregate/ | BLOCKED_EXTERNAL | 可复算汇总及配对审计需真实合格结果 |
| report.md | BLOCKED_EXTERNAL | 需真实数据、参数/指标、至少两个真实失败案例、局限、贡献与 AI 辅助说明 |
| demo.mp4 | BLOCKED_EXTERNAL | 约 1～2 分钟本人课题演示，不能以本机 synthetic 验收录像代替 |

徐文杰的个人包不在本工作线交付范围，不生成或核定其个人素材、报告与实验。

## roadmap 8.3 功能门槛与 M6 完成条件

| 门槛 | 状态 | 实际边界 |
|---|---|---|
| 两种任务能运行 | BLOCKED_EXTERNAL | 两种诊断跟踪/动作路径已运行，滑块/圆的完整交互尚缺 |
| 数据来源独立、清洗可追溯 | BLOCKED_EXTERNAL | 清洗软件已验证，个人数据链尚未建立 |
| 失败帧不误控 | BLOCKED_EXTERNAL | LOST/UNKNOWN 与重预热已验证，控件冻结仍需组件联调 |
| 结果可复算 | BLOCKED_EXTERNAL | 数值评估与配对审计已通过 synthetic 测试，无个人正式结果 |
| Windows 验证有证据 | BLOCKED_EXTERNAL | 本机诊断范围已有，第二台及完整产品待验收 |

简单背景准确率 ≥85%、各类召回 ≥75%、IoU≥0.5 比例 ≥80%、640 宽算法 FPS≥15 是建议实验目标，当前均无真实实验结论。processing_ms 尚缺 control 耗时，不能据此声称完整算法 FPS 达标。

M6.1 的 README/指南/模板仍缺；M6.2 第二台与完整功能待验收；M6.3 个人提交包仍缺。M6.4 的索引、贡献说明和逐项审核可完成，最终交付验收仍被上述外部输入阻塞。解除阻塞后按顺序完成：X 组件交接 → L 完整集成与两台验收 → 本人采集/标注/调参冻结 → 14 次正式运行及审计 → 报告/演示/课程包 → 更新索引与版本并重新核对。不得仅因清单已写完将全项目标为 DONE。
