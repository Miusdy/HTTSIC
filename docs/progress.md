# 开发进度

更新：2026-11-16（Asia/Shanghai）。本文档记录李磊（lilei）与徐文杰（xuwenjie）两个工作线的进度；本轮由**徐文杰（xuwenjie）**操作，分工说明见 docs/contributions.md。本轮按用户“上游的 M1 不完善，用本地代码完善上游 M1”授权，在上游 `234685f`（M2.1）基线上补齐 roadmap 4.2/4.5 的结果契约与动作判定接入；此部分属**对李磊主责框架模块的协作完善**，不主张主责。M1.1、M1.3 已完成；真实短片仍缺，M1.2 保持 BLOCKED_EXTERNAL。徐文杰设备与组件缺件只影响对应验收，不阻塞独立核心开发。AI 实际辅助见 docs/contributions.md。

下表保留全项目进度便于交接，不表示本工作线负责全部任务。当前执行范围为 `[P:徐文杰]` 和联合任务中的徐文杰部分；李磊框架模块仅作协作完善，其主责归属不变。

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
| M2.1 | DONE（上游提交） | 李磊 | motion.py；main.load_config 完整字段校验；tests/test_motion.py——实现位于上游 `234685f`，作者归属按其原提交 | 19 项新增测试＋15 项 M1 回归，共 34 项通过；.local/m21-precommit-20261116-114547/unittest.txt | 仅动作核心与配置；已修复默认阈值浮点边界；未接入主循环，不代表手部效果或控件联调通过 |
| M2.2 | TODO | 徐文杰 | — | — | widgets/overlay 与 test_widgets 待本人开发 |
| M2.3 | BLOCKED_EXTERNAL | 李磊（框架）／徐文杰（控件） | 已完成部分：MotionJudge 接入主循环、baseline/improved 双变体、R 重选框与 reset/reset_cancelled 事件、--eval 禁用 R——均属上游 `234685f` 基线之上的**协作完善**。缺失部分：控件调用与完整 overlay | 全量 53 项 unittest 通过；合成短片 KCF 全程 RIGHT、CSRT 后段 APPROACH | 外部依赖 X 的 widgets/overlay 组件，主责仍在徐文杰；control_value 列按约定留空 |
| M2.4 | BLOCKED_EXTERNAL | 李磊/徐文杰 | motion 单元测试部分已通过 | 53 项自动测试日志；不含 widget 测试 | 待控件组件与两种任务真实短片，再完成联合回归 |
| M3.1 | DONE（协作完善） | 李磊 | result_io.py：逐帧 predictions.csv（12 列）、events.csv、run.json、annotated 视频写入 | tests/test_results.py 19 项；端到端 30 帧产物齐全 | 在上游基线之上补齐，不主张对上游 `main.py` 原创实现的主责 |
| M3.2 | DONE（协作完善） | 李磊 | run.json 保存 status/stop_reason/initial_roi/config/versions；predictions 记录真实状态（首帧 UNKNOWN、LOST、interrupted） | 首帧/LOST/中断/目录冲突均有断言；JSON 非有限值转 null | 分项事实统计与评估入口归 M5 |
| M3.3 | DONE（协作完善） | 李磊 | 同视频同 ROI 重跑核验；结果目录拒绝覆盖 | 两次运行 30 帧、11 列零差异，内容哈希一致；非空目录抛错且原文件未动，证据 `.local/verify/M3.3-rerun-report.txt` | 仅 synthetic 素材，非实拍短片 |
| M4.1–M4.3 | TODO | 徐文杰/李磊/各自 | — | — | 采集清洗工具及个人数据未开始 |
| M5.1–M5.4 | TODO | 李磊/徐文杰/各自 | — | — | 评估、绘图、正式实验未开始 |
| M6.1–M6.4 | TODO | 李磊/徐文杰/各自 | — | — | 整体验收和交付未开始 |

M0 尚不整体标为 DONE，但李磊负责的 M0 开发与本机环境工作已完成。M0 当轮未创建业务测试；M1 新增 15 项测试，M2.1 含提交复核共新增 19 项。未创建课程数据、人工标注或实验指标，未修改 roadmap、原开发文档或徐文杰主责组件。M0 提交为 eb4c40f。上游 `Miusdy/HTTSIC` 的 `e097e69`（M1）与 `234685f`（M2.1）署名 `[李磊]`，属李磊主责实现；本地 `codex/m1-complete-results` 在其之上只做协作性完善。用户随后授权验证 M2.1 并提交本地 Git，本次提交信息以 Git 历史为准，未推送远端。

配置说明：两份 JSON 保留 roadmap 4.3 的 12 个公共字段与默认值，由 CLI --task 选择。M2.1 将 load_io_config 更名为 load_config，校验完整字段、数值类型/范围、编码组合，以及 eval_warmup_s 至少覆盖 window_s＋confirm_s。baseline 覆盖与 --variant 留待后续实验入口，未进行实拍调参。

当前主循环输出 predictions.csv、events.csv、run.json、raw_boxes.csv、m1_run.json 与 annotated.mp4/.avi。annotated 与 raw_boxes/m1_run 属 M1 诊断血缘，按 roadmap 4.5 统一命名为 annotated；predictions.csv 才是动作判定的正式产物。画面 INIT/TRACKING/LOST 是诊断文字，不是动作分类。--eval 现为合法参数，仅对 --video 生效并强制 student→task 配对（lilei→kcf、xuwenjie→csrt），评估模式下禁用 R 重选框。MotionJudge 已接入主循环：首帧播种历史并强制 UNKNOWN，跟踪无效则 reset 后判 LOST，二者都冻结控件。控件值 control_value 在 X 的 widgets 落地前留空，不写 0。

后续任务：X 的 widgets/overlay 到位后推进 M2.4 联合回归；真实短片提供后补 M1.2。固定接口以 roadmap 4.1 为准，交接细节见 docs/acceptance.md；第二台设备问题只影响对应验收项。

提交前复核（2026-11-16）：对照 M1 任务和数据边界检查实现，未发现阻塞软件提交的问题；重新执行 pip check、环境默认 API 检查、15 项 unittest 和 --help，全部通过。证据另存 `.local/m1-precommit-environment-20261116.json` 与 `.local/m1-precommit-tests-20261116.txt`。保留先前原生 GUI 证据，未重做 GUI 或声称实拍验收完成。

M2.1 提交前复核（2026-11-16）：补充默认 ±0.02/±0.08 阈值测试，实际复现浮点舍入导致 3 个等阈值子用例误判运动；比较时吸收 1e-12 的绝对舍入误差，保留原始特征值，阈值两侧 1e-8 的子用例仍能区分。修复后全量 34 项测试、pip check、默认环境检查与 --help 均通过。证据另存 `.local/m21-precommit-20261116-114547/`，不覆盖开发阶段日志。M2.1 范围已具备提交条件；组件集成、真实手部与第二台 Windows 的待验收边界不变。

M1 补全（2026-11-16，协作完善）：以上游 `234685f` 为基线，不动其 motion/tracking/video_io 实现，只补三处缺口——新增 result_io.py（roadmap 4.5 结果契约）、新增 synthetic.py（合成素材，文件名强制含 synthetic）、扩展 main.py（MotionJudge 接入、predictions/events、--variant、R 重选框）。上游 34 项测试原样保留并全部通过；本轮新增 16 项（tests/test_results.py），全量 50 项通过。三处测试断言随契约调整：annotated 替代 tracked 命名、--eval 从“拒绝”改为“限定配对”、无效框不落坐标对齐上游语义。端到端实跑 30 帧合成短片，KCF 22 帧 RIGHT／2 帧 STILL／6 帧 UNKNOWN，CSRT 9 帧 APPROACH／15 帧 STILL／6 帧 UNKNOWN，两跟踪器动作语义按设计分离。未做：控件联调、真实手部效果、指标统计。ResultError 继承 ValueError 以兼容上游异常契约。

归属边界：本项是在已有上游实现之上做补齐，属**协作完善**，不构成对上游 `main.py`/`motion.py`/`tracking.py`/`video_io.py` 原创实现的主责主张，也不把 M3.1–M3.3、M2.3 记作本人独立完成的里程碑。这些文件在 roadmap 中属**李磊主责**的框架模块，其主责归属不因本项完善而改变；本人主责的 `widgets.py`、`overlay.py`、`plots.py`、`record.py`、`scripts/check_environment.py`、`tests/test_widgets.py`、README 及采集模板尚未开始。

审查修复（2026-11-17，李磊复审反馈）：复审复现三处结果契约问题，已全部修复并补回归测试。

1. `predictions.csv` 的 `bbox_valid` 混入 API 成功状态，与同帧 `raw_boxes.csv` 不一致。现改为只表框的几何有效性，与 `raw_boxes.csv` 同义；坐标是否落盘另由 `tracker_ok` 决定。回归测试：tracker 返回 `(False, 合法框)` 时两文件 `bbox_valid` 均为 1、坐标为空、状态 LOST。
2. `_cell` 把浮点截断到 6 位小数，会改变预热边界的评分帧集合、损失阈值附近的特征精度。现改为 `repr` 双精度往返表示，读回与原值完全相等。回归测试：5 个高精度值往返无损，`0.0`/`None`/`NaN`/`Inf` 行为正确。
3. 初始 ROI 被取消时未产出 `events.csv`，违反“零事件保留表头”的约定。现将 EventWriter 提前到交互式选区之前创建。回归测试：初始取消后 `events.csv` 存在且仅含表头，状态为 `interrupted` / `roi_cancelled`。

修复后全量 **53 项**测试通过（上游 34 + 结果契约 19）。补齐 M3.3 重跑核验证据：同视频同 ROI 两次运行均为 30 帧、11 个字段零差异、内容哈希一致；对非空目录重跑被拒绝且原文件未改动，证据 `.local/verify/M3.3-rerun-report.txt`。

文档同步更正：设备缺件事实改为“徐文杰设备与组件缺件”（既有记录是徐文杰摄像头不可用，不随工作线身份替换事实）；M2.3 由约定外的 `PARTIAL` 改为 `BLOCKED_EXTERNAL` 并分列已完成部分与外部依赖；M3.1–M3.3 拆为分项状态，按各自实际完成程度标注。
