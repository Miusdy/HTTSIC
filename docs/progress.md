# 开发进度

更新：2026-11-17（Asia/Shanghai）。开发人员：李磊（lilei）。本轮按用户“继续完成 M3.1”授权，完成独立结果保存模块及测试。M2.1 已提交为 234685f；M2.3 仍缺徐文杰的 widgets/overlay，M3 存储尚未接入主循环。真实短片仍缺，M1.2 保持 BLOCKED_EXTERNAL。外部缺件只影响对应集成与验收，不阻塞独立核心开发。AI 实际辅助见 docs/contributions.md。

下表保留全项目进度便于交接，不表示本工作线负责全部任务。当前执行范围为 `[L]`、`[P:李磊]` 和联合任务中的李磊部分；徐文杰组件作为协作依赖跟踪。

| ID | 状态 | 主责 | 实际产物 | 验证命令/证据 | 待解决问题 |
|---|---|---|---|---|---|
| ENV-LOCAL | DONE | AI 辅助准备，人员待验收 | 依赖、IDE 配置、环境报告 | docs/environment.md；.local/environment-final.json；pip check | 本机基础环境就绪，不能替代业务验收 |
| AGENTS | DONE | AI 辅助整理，人员待审核 | 根目录 AGENTS.md | 根据两份文档与本地实测构建 | 后续按实际实现维护 |
| M0.1 | DONE | 李磊 | 检查现有指令/文件；本地 Git main；.gitignore；进度记录；config/kcf.json、config/csrt.json | .local/m0-foundation-check.json：两份配置各 12 项与 roadmap 4.3 一致；11 个忽略路径、6 个应保留路径检查通过；git status 检查 | 用户已授权提交/推送；配置加载属于 M2.1 |
| M0.2 | DONE | 徐文杰（规划归属；身份明确前由 AI 实现） | scripts/check_environment.py | 默认 API、--help、编码/绘图、GUI/ROI、摄像头实测 | 保留既有成果；后续不由本工作线主动扩展，不表示本人已完成阅读验收 |
| M0.3 | DONE | 李磊 | 本机 Windows 验证、精确 requirements.txt、环境记录 | .local/environment-final.json 的 GUI/ROI 原生证据；本轮 .local/environment-m0-recheck.json 的双 tracker、摄像头、编码/绘图；pip check 通过 | DONE 仅指该任务的本机验证与锁定；学生本人阅读/人工验收尚未记录 |
| M0-PAIR | BLOCKED_EXTERNAL | 徐文杰提供本人信息；李磊汇总 | 李磊本机为 Miniconda base / CPython 3.14.10 x64；徐文杰解释器信息尚缺 | docs/environment.md；2026-11-16 用户说明徐文杰摄像头不可用、暂未调整 | 待本人解释器信息及设备恢复；第二台完整复验归 M6.2，不将本机证据代替第二台 |
| M1.1 | DONE | 李磊 | main.py、tracking.py、video_io.py：CLI、输入/缩放/时间戳、两种 tracker、ROI、框显示、Q/关闭退出、释放资源 | 15 项 unittest；原生 Windows ROI 确认/取消、KCF/CSRT 框显示与 Q 退出；docs/acceptance.md | 本轮摄像头业务路径为模拟测试，真实手部效果归 M1.2；M1 最小框绘制不接管 X 的 overlay |
| M1.2 | BLOCKED_EXTERNAL | 李磊 | raw_boxes.csv 已支持原始 x/y/w/h/area 时序记录 | 用户于 2026-11-16 明确暂时没有短片 | 待真实横移、远近短片；未验证手部跟随效果或 CSRT 真实尺度曲线，synthetic 不能替代 |
| M1.3 | DONE | 李磊 | --no-display、合成生成逻辑、tests/test_pipeline.py、CSV/视频读回验证 | 两种真实 tracker 各处理 12 帧，CSV/解码帧数一致；mp4v/MP4 和 MJPG/AVI、空格路径通过；.local/m1-20261116/unittest.txt | 仅软件验证，不产生课程实验或个人真值 |
| M2.1 | DONE | 李磊 | motion.py；main.load_config 完整字段校验；tests/test_motion.py | 19 项新增测试＋15 项 M1 回归，共 34 项通过；.local/m21-precommit-20261116-114547/unittest.txt | 仅动作核心与配置；已修复默认阈值浮点边界；未接入主循环，不代表手部效果或控件联调通过 |
| M2.2 | TODO | 徐文杰 | — | — | widgets/overlay 与 test_widgets 待本人开发 |
| M2.3 | BLOCKED_EXTERNAL | 李磊 | 接口已由 roadmap 4.1 固定 | docs/acceptance.md 的 M2.1 交接约定 | 缺 X 的 widgets/overlay；R/取消/控件接入未实现，本轮不接管组件 |
| M2.4 | BLOCKED_EXTERNAL | 李磊/徐文杰 | motion 单元测试部分已通过 | 34 项自动测试日志；不含 widget 测试 | 待控件组件与两种任务真实短片，再完成联合回归 |
| M3.1 | DONE | 李磊 | result_io.py；tests/test_result_io.py；复用 video_io 的 writer/解码检查 | 11 项新增测试＋34 项回归，共 45 项通过；.local/m31-20261117-102014/unittest.txt | DONE 指独立存储模块；主入口尚未调用，不代表 M3 完整闭环完成 |
| M3.2 | TODO | 李磊 | M3.1 已提供元信息和状态保存接口 | 组件级状态/配置/版本保存已验证 | 待主流程接入真实动作、控件、事件及运行生命周期；不伪造缺失组件数据 |
| M3.3 | TODO | 李磊 | M3.1 已验证存储帧数、索引与拒绝覆盖 | synthetic 存储测试 | 同视频同 ROI 的完整 M3 主流程重跑仍待集成 |
| M4.1–M4.3 | TODO | 徐文杰/李磊/各自 | — | — | 采集清洗工具及个人数据未开始 |
| M5.1–M5.4 | TODO | 李磊/徐文杰/各自 | — | — | 评估、绘图、正式实验未开始 |
| M6.1–M6.4 | TODO | 李磊/徐文杰/各自 | — | — | 整体验收和交付未开始 |

M0 尚不整体标为 DONE，但李磊负责的 M0 开发与本机环境工作已完成。M0 当轮未创建业务测试；M1 新增 15 项测试，M2.1 含提交复核共新增 19 项。未创建课程数据、人工标注或实验指标，未修改 roadmap、原开发文档或徐文杰主责组件。M0 提交为 eb4c40f，M1 提交为 e097e69。用户随后授权验证 M2.1 并提交本地 Git，本次提交信息以 Git 历史为准，未推送远端。

配置说明：两份 JSON 保留 roadmap 4.3 的 12 个公共字段与默认值，由 CLI --task 选择。M2.1 将 load_io_config 更名为 load_config，校验完整字段、数值类型/范围、编码组合，以及 eval_warmup_s 至少覆盖 window_s＋confirm_s。baseline 覆盖与 --variant 留待后续实验入口，未进行实拍调参。

当前主循环仍输出 raw_boxes.csv、tracked.mp4（或 .avi）和 m1_run.json，明确属于原始跟踪诊断；它尚未调用 M3.1 的 ResultWriter，不能用于正式评估。M3.1 模块独立支持 predictions.csv/run.json/events.csv/annotated 视频，目前仅由 synthetic 测试调用。画面 INIT/TRACKING/LOST 是 M1 诊断文字，不是动作分类；--eval 明确拒绝。MotionJudge 已可独立调用，主循环中的 R/动作历史/控件/完整 overlay 接入留待 M2.3；不将 M3 整体标为完成。

后续任务：X 的 widgets/overlay 到位后推进 M2.3/M2.4，并将 ResultWriter 接入主循环完成 M3.2/M3.3；真实短片提供后补 M1.2。等待期间可在另行授权后推进 M4.2 独立清洗工具，不把缺组件的完整闭环记为完成。固定接口以 roadmap 4.1 为准，交接细节见 docs/acceptance.md；第二台设备问题只影响对应验收项。

M3.1 验证（2026-11-17）：ResultWriter 使用上下文管理释放 CSV/video，逐帧成对写出，按契约校验首帧、LOST/UNKNOWN 空值及连续索引；事件即使为空也保留表头；run.json 保存配置快照、版本及可取得的 Git HEAD/工作区修改状态，不把 HEAD 冒充未提交代码版本。正常结束须显式 finish，默认退出为 interrupted；完成前实际解码视频，失败不会标 completed。支持 UTF-8 BOM CSV、JSON 非有限值转 null，非空目录拒绝覆盖。main.py 和 X 模块未改动，未生成真实个人成果。用户随后授权复核并提交本地 Git，提交标识以 Git 历史为准，不推送远端。

M3.1 提交前复核（2026-11-17）：未发现阻塞本次独立模块提交的问题；45 项 unittest、pip check、默认环境检查、main.py --help 再次通过。日志另存 `.local/m31-precommit-20261117-102304/`，主流程集成、实拍及第二台 Windows 的待验收边界不变。

提交前复核（2026-11-16）：对照 M1 任务和数据边界检查实现，未发现阻塞软件提交的问题；重新执行 pip check、环境默认 API 检查、15 项 unittest 和 --help，全部通过。证据另存 `.local/m1-precommit-environment-20261116.json` 与 `.local/m1-precommit-tests-20261116.txt`。保留先前原生 GUI 证据，未重做 GUI 或声称实拍验收完成。

M2.1 提交前复核（2026-11-16）：补充默认 ±0.02/±0.08 阈值测试，实际复现浮点舍入导致 3 个等阈值子用例误判运动；比较时吸收 1e-12 的绝对舍入误差，保留原始特征值，阈值两侧 1e-8 的子用例仍能区分。修复后全量 34 项测试、pip check、默认环境检查与 --help 均通过。证据另存 `.local/m21-precommit-20261116-114547/`，不覆盖开发阶段日志。M2.1 范围已具备提交条件；组件集成、真实手部与第二台 Windows 的待验收边界不变。
