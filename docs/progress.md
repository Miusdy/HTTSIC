# 开发进度

更新：2026-11-24（Asia/Shanghai）。开发人员：李磊（lilei）。P0 四项已完成：主工作区同步 main 并保留 HIK 记录、单次评估接入图表、本机完整控件原生窗口验收、两段本人实拍工程验证。真实素材先后使用大框与掌部框，保留大框漂移失败结果；本轮不产生正式准确率或徐文杰个人成果。第二台 Windows、完整个人采集/标注/正式实验和最终课程交付仍待完成。下文历史阶段记录保留原事实。

下表保留全项目进度便于交接，不表示本工作线负责全部任务。当前执行范围为 `[L]`、`[P:李磊]` 和联合任务中的李磊部分；徐文杰组件作为协作依赖跟踪。

| ID | 状态 | 主责 | 实际产物 | 验证命令/证据 | 待解决问题 |
|---|---|---|---|---|---|
| ENV-LOCAL | DONE | AI 辅助准备，人员待验收 | 依赖、IDE 配置、环境报告 | docs/environment.md；.local/environment-final.json；pip check | 本机基础环境就绪，不能替代业务验收 |
| AGENTS | DONE | AI 辅助整理，人员待审核 | 根目录 AGENTS.md | 根据两份文档与本地实测构建 | 后续按实际实现维护 |
| M0.1 | DONE | 李磊 | 检查现有指令/文件；本地 Git main；.gitignore；进度记录；config/kcf.json、config/csrt.json | .local/m0-foundation-check.json：两份配置各 12 项与 roadmap 4.3 一致；11 个忽略路径、6 个应保留路径检查通过；git status 检查 | 用户已授权提交/推送；配置加载属于 M2.1 |
| M0.2 | DONE | 徐文杰（规划归属；身份明确前由 AI 实现） | scripts/check_environment.py | 默认 API、--help、编码/绘图、GUI/ROI、摄像头实测 | 保留既有成果；后续不由本工作线主动扩展，不表示本人已完成阅读验收 |
| M0.3 | DONE | 李磊 | 本机 Windows 验证、精确 requirements.txt、环境记录 | .local/environment-final.json 的 GUI/ROI 原生证据；本轮 .local/environment-m0-recheck.json 的双 tracker、摄像头、编码/绘图；pip check 通过 | DONE 仅指该任务的本机验证与锁定；学生本人阅读/人工验收尚未记录 |
| M0-PAIR | DONE | 徐文杰提供本人信息；李磊汇总 | 李磊：Miniconda base / CPython 3.14.10 x64；徐文杰：Miniconda base / CPython 3.14.7 x64，摄像头 HIK 2K（USB VID_2BDF/PID_028A，MSMF，640×480，实测约 29.5 fps） | 本机实测；docs/environment.md 仍为李磊机器记录 | 两人信息已明确；徐文杰本机细节未并入 environment.md（李磊主责）；第二台完整复验归 M6.2 |
| M1.1 | DONE | 李磊 | main.py、tracking.py、video_io.py：CLI、输入/缩放/时间戳、两种 tracker、ROI、框显示、Q/关闭退出、释放资源 | 15 项 unittest；原生 Windows ROI 确认/取消、KCF/CSRT 框显示与 Q 退出；docs/acceptance.md | 本轮摄像头业务路径为模拟测试，真实手部效果归 M1.2；M1 最小框绘制不接管 X 的 overlay |
| M1.2 | DONE | 李磊 | 两段 HIK 实拍工程短片；KCF 横移与 CSRT 掌部框面积变化已观察 | 本轮 acceptance.md；537/540 行与解码帧一致；保留大框失败结果及掌部 ROI 复验 | 仅两段工程验证及抽帧检查；无人工真值/准确率，不能推及正式数据集 |
| M1.3 | DONE | 李磊 | --no-display、合成生成逻辑、tests/test_pipeline.py、CSV/视频读回验证 | 两种真实 tracker 各处理 12 帧，CSV/解码帧数一致；mp4v/MP4 和 MJPG/AVI、空格路径通过；.local/m1-20261116/unittest.txt | 仅软件验证，不产生课程实验或个人真值 |
| M2.1 | DONE | 李磊 | motion.py；main.load_config 完整字段校验；tests/test_motion.py | 19 项新增测试＋15 项 M1 回归，共 34 项通过；.local/m21-precommit-20261116-114547/unittest.txt | 动作现已接入诊断主循环；不代表手部效果或控件联调通过 |
| M2.2 | DONE | 徐文杰 | widgets.py、overlay.py、tests/test_widgets.py、tests/test_overlay.py | 55 项单元测试（widgets 31 ＋ overlay 24）；突变验证覆盖冻结、边界钳制、方向映射、状态配色与“输入画面不可修改” | 仅单元验证；接入主循环另提 PR |
| M2.3 | DONE | 李磊 | R 基础逻辑（M2.3-CORE）＋控件接入：widgets/overlay 接入显示链路、control_value 逐帧写入、控制 dt 在首帧与 reset 后归零、--eval 改为仅视频生效 | 全量 202 项 unittest 通过；合成短片 KCF 滑块 0.5→1.0；带控件的成对重跑 11 列零差异 | 本轮已补完整控件原生 R 与实拍基础回归；正式实验仍待完成 |
| M2.3-CORE | DONE | 李磊 | main.py 的 R 重选、取消保留 tracker、重预热、reset/reset_cancelled 事件；循环内 eval 禁 R | .local/m23-core-20261118-203208/unittest.txt；新增 5 项，全量 87 项通过 | DONE 限软件逻辑与 synthetic/mock 验证；CLI --eval 仍拒绝；原生 R 已补验，控件验收未完成 |
| M2.4 | DONE | 李磊/徐文杰 | motion/widget/overlay 回归及两种任务真实短片基础联调 | 205 项 unittest；两段实拍掌部 ROI 跟随及控件响应；见本轮验收记录 | 仅基础回归；遮挡、快速运动、长时稳定性和正式指标待个人实验 |
| M3.1 | DONE | 李磊 | result_io.py；tests/test_result_io.py；复用 video_io 的 writer/解码检查 | 11 项新增测试＋34 项回归，共 45 项通过；.local/m31-20261117-102014/unittest.txt | 本轮已接入诊断主流程，不代表完整控件闭环完成 |
| M3.2 | DONE | 李磊 | 协作完善：诊断主流程（见 M3.2-CORE）＋ M2.3 接入后的 control_value 逐帧写入、overlay 与 R 事件齐备 | 合并后 202 项 unittest 通过；run.json 为 interactive_control，control_available 与 evaluation_eligible 均为 true | 本轮实拍工程输出已检查；无正式准确率结论 |
| M3.2-CORE | DONE | 李磊 | main.py 接入 MotionJudge/ResultWriter，真实状态、ROI/配置/版本、退出事件、异常阶段 | 两任务真实 tracker 闭环；注入框配合真实 judge 的动作/重预热；退出/故障检查 | 控件值明确留空，evaluation_eligible=false；仅完成不依赖 X 的部分 |
| M3.3 | DONE | 李磊 | 协作完善：成对重跑（见 M3.3-CORE）＋ 带 control_value 的 11 列逐行比对 | 两次 40 帧运行零差异、内容哈希一致；非空目录拒绝覆盖 | 仅 synthetic 素材；实拍效果另归 M1.2 |
| M3.3-CORE | DONE | 李磊 | tests/test_pipeline.py：两种真实 tracker 独立进程成对重跑、复用已保存 ROI/配置、完整结果防覆盖 | .local/m33-20261117-103641/unittest.txt；每次 18 行预测/18 帧解码，坐标/索引/时间戳一致，原文件哈希不变 | 仅 synthetic motion_diagnostic 软件验收，不是个人实验 |
| M4.1 | DONE | 徐文杰 | record.py、docs/collection-guide.md、docs/report-template.md、data/README.md | 25 项单元测试（合成帧与模拟 capture，不打开摄像头）；manifest 字段复用 prepare_data 同一定义 | 本机摄像头硬件不可用，真实采集与帧率稳定性未验证 |
| M4.2 | DONE | 李磊 | prepare_data.py、tests/test_prepare_data.py：计划校验、裁剪/复制/排除、实际日志、原片只读 | 9 项新增测试，全量 60 项通过；.local/m42-20261117-160015/ | 仅 synthetic 软件验证；真实个人素材待提供 |
| M4.3 | BLOCKED_EXTERNAL | 各自 | 李磊：两段实拍工程素材与清洗日志（data/lilei，忽略目录）；徐文杰：12 段 CSRT（6 simple / 3 clutter / 3 challenge，5 tune + 7 test），清洗后每段 720 帧、12 份标签全覆盖 | 徐文杰侧 data/xuwenjie 的 manifest/cleaning_plan/cleaning_log 各 12 行，cleaning_log 全部 completed；audit 记录 12 段 raw 哈希齐全 | 李磊侧仍缺完整 12 段；徐文杰侧 bbox_gt 未产出，IoU 指标保持 null |
| M5.1 | DONE | 李磊 | evaluate.py、tests/test_evaluate.py；main.py 的 variant/生效配置记录 | 新增 14 项，全量 74 项测试通过；.local/m51-20261117-160540/unittest.txt | 仅软件及 synthetic fixture 验证；现有诊断结果仍不可正式评估 |
| M5.2 | DONE | 徐文杰 | plots.py、tests/test_plots.py：混淆矩阵与特征曲线，不归一化、不重算分母 | 24 项单元测试；突变验证覆盖归一化、缺失值填 0、阈值排序；全量 202 项通过 | 李磊本轮在 evaluate.py 完成调用接入；独立绘图模块归属不变 |
| M5.3 | BLOCKED_EXTERNAL | 各自 | 徐文杰：tune 集 5 段上比较 4 组参数后冻结 area_ratio_threshold=0.05；7 段 test × baseline/improved 共 14 次正式运行完成 | results/xuwenjie/test_final：14 个运行目录 + aggregate.json + audit.json（automatic_checks_passed=true，7/7 配对）；分析见 deliverables/xuwenjie/report.md（本地不入库） | 李磊本人的调参与正式实验尚未完成 |
| M5.4 | BLOCKED_EXTERNAL | 李磊 | 自动检查见 M5.4-AUTO | 尚无个人正式成对实验 | 待个人素材、人工标注及调参历史人工核验 |
| M5.4-AUTO | DONE | 李磊 | evaluate.py --audit；main.variant_config 共用完整配置校验和成对派生 | 新增 8 项，全量 82 项 unittest 通过；.local/m54-20261117-161711/ | 仅 synthetic 软件验证；自动检查不能证明未查看测试结果调参 |
| M6.1 | DONE | 徐文杰 | README.md、docs/collection-guide.md、docs/report-template.md | 逐条执行 README 命令：pip check、环境自检、全量 unittest 均通过 | 文档命令未在真实素材下复验 |
| M6.2 | BLOCKED_EXTERNAL | 李磊 | 实机验收表、本机诊断复验、第二台复验步骤 | docs/acceptance.md 的 M6.2 当前验收表；docs/environment.md | 第二台 Windows 证据仍缺；本机完整控件与两段实拍基础验收已补 |
| M6.2-LOCAL | DONE | 李磊 | 当前完整控件版本本机复验；两种 task 原生 R/Q、首次 ROI、eval 禁 R/EOF 与实拍短片 | 本轮 .local/p0-20261124/；205 项测试，GUI 339/303 帧及 eval 各 240 帧读回一致 | 本机/本轮素材范围；第二台 Windows、完整课程数据与指标仍未验收 |
| M6.3 | BLOCKED_EXTERNAL | 各自 | 徐文杰：个人实验报告已完成（deliverables/xuwenjie/report.md，12 节，含延迟统计与两张图）；李磊：— | deliverables/xuwenjie/report.md（本地不入库），数据源 results/xuwenjie/test_final | 徐文杰侧尚缺 demo.mp4 与课程提交包打包；李磊侧报告与演示未完成 |
| M6.4 | BLOCKED_EXTERNAL | 李磊 | 当前交付索引及完成条件审核已完成 | docs/delivery_index.md | 第二台验收、完整个人课程包、模板/指南交接与交付索引更新仍待完成 |
| M6.4-INDEX | DONE | 李磊 | docs/delivery_index.md；deliverables/lilei/submission_index.md；版本/贡献与逐项核对 | .local/m64-20261118/inventory.json：文件、链接、版本和忽略规则检查 | DONE 限当前交付整理；个人索引不入 Git，不是完整课程包 |

M0 尚不整体标为 DONE，但李磊负责的 M0 开发与本机环境工作已完成。M0 当轮未创建业务测试；M1 新增 15 项测试，M2.1 含提交复核共新增 19 项。未创建课程数据、人工标注或实验指标，未修改 roadmap、原开发文档或徐文杰主责组件。M0 提交为 eb4c40f，M1 提交为 e097e69。用户随后授权验证 M2.1 并提交本地 Git，本次提交信息以 Git 历史为准，未推送远端。

配置说明：两份 JSON 保留 roadmap 4.3 的 12 个公共字段与默认值，由 CLI --task 选择。M2.1 将 load_io_config 更名为 load_config，校验完整字段、数值类型/范围、编码组合，以及 eval_warmup_s 至少覆盖 window_s＋confirm_s。M5.1 已增加 --variant baseline|improved（默认 improved）；baseline 仅覆盖 ema_alpha=1.0、confirm_s=0.0，保持共同 eval_warmup_s 并保存最终配置。未进行实拍调参。

当前主循环输出 predictions.csv、run.json、events.csv、annotated.mp4（或 .avi），通过真实 MotionJudge 产生动作状态。新运行不再写 raw_boxes.csv/tracked 视频/m1_run.json，历史结果不修改；原始面积可由 predictions 的 w*h 复算。因缺少 X 组件，输出明确为 motion_diagnostic，control_available=false、evaluation_eligible=false、control_value 留空；这仅是诊断扩展，不是完整正式结果契约。processing_ms 只计 tracker update 与 judge，排除 I/O/绘制/等待，首帧留空；缺少 control 耗时不能称为完整算法 FPS。--eval 仍拒绝；R 基础逻辑已完成，控件/完整 overlay 与控制 dt 待 M2.3 联调，不将 M3 整体标为完成。

后续任务：X 的 widgets/overlay 到位后推进 M2.3/M2.4，补齐真实 control_value、control 耗时、ROI 暂停后的控制 dt 与 R 控件值保持，解除诊断限制后验收完整 M3.2/M3.3；真实短片提供后补 M1.2。M4.2、M5.1 与 M5.4 自动检查已完成；个人数据就绪后开展 M5.3，再用 --audit 核验本人正式实验并人工审核调参历史。固定接口以 roadmap 4.1 为准；第二台设备问题只影响对应验收项。

M3.1 验证（2026-11-17）：ResultWriter 使用上下文管理释放 CSV/video，逐帧成对写出，按契约校验首帧、LOST/UNKNOWN 空值及连续索引；事件即使为空也保留表头；run.json 保存配置快照、版本及可取得的 Git HEAD/工作区修改状态，不把 HEAD 冒充未提交代码版本。正常结束须显式 finish，默认退出为 interrupted；完成前实际解码视频，失败不会标 completed。支持 UTF-8 BOM CSV、JSON 非有限值转 null，非空目录拒绝覆盖。main.py 和 X 模块未改动，未生成真实个人成果。用户随后授权复核并提交本地 Git，提交标识以 Git 历史为准，不推送远端。

M3.1 提交前复核（2026-11-17）：未发现阻塞本次独立模块提交的问题；45 项 unittest、pip check、默认环境检查、main.py --help 再次通过。日志另存 `.local/m31-precommit-20261117-102304/`，主流程集成、实拍及第二台 Windows 的待验收边界不变。

提交前复核（2026-11-16）：对照 M1 任务和数据边界检查实现，未发现阻塞软件提交的问题；重新执行 pip check、环境默认 API 检查、15 项 unittest 和 --help，全部通过。证据另存 `.local/m1-precommit-environment-20261116.json` 与 `.local/m1-precommit-tests-20261116.txt`。保留先前原生 GUI 证据，未重做 GUI 或声称实拍验收完成。

M2.1 提交前复核（2026-11-16）：补充默认 ±0.02/±0.08 阈值测试，实际复现浮点舍入导致 3 个等阈值子用例误判运动；比较时吸收 1e-12 的绝对舍入误差，保留原始特征值，阈值两侧 1e-8 的子用例仍能区分。修复后全量 34 项测试、pip check、默认环境检查与 --help 均通过。证据另存 `.local/m21-precommit-20261116-114547/`，不覆盖开发阶段日志。M2.1 范围已具备提交条件；组件集成、真实手部与第二台 Windows 的待验收边界不变。

M3.2 提交前复核（2026-11-17）：Codex 审查主循环、存储扩展与测试，未发现阻塞诊断核心提交的问题；49 项 unittest、pip check、默认环境检查及 --help 再次通过。证据另存 `.local/m32-precommit-20261117-103241/`。完整 M3.2 的外部依赖状态不变，未新增实拍或 GUI 验收。

## M3.3 诊断重跑验收（2026-11-17）

新增 2 项回归测试，全量 51 项通过。同一 18 帧、29.97 FPS synthetic 视频分别经 KCF/MP4 和 CSRT/AVI 各运行两次；第二次从首次 run.json 复用 ROI 与生效配置。验证 640×480 → 320×240 后的首框坐标、全部连续索引和源时间、逐帧输出解码数量，以及两次观察字段一致。另对完整结果重跑，检查输入未打开且四个结果文件 SHA-256 不变。业务实现无需改动；完成的是可复现验证，不扩展功能范围。环境/CLI 检查通过，证据见同目录。完整控件重跑、实拍、第二台 Windows 和学生本人验收仍待完成。

M3.3 提交前复核（2026-11-17）：51 项 unittest、pip check、默认环境 API 与 CLI 帮助再次通过；证据另存 `.local/m33-precommit-20261117-103912/`。差异与提交范围检查通过，未发现阻塞本轮提交的问题。完整控件集成及实拍等外部验收边界不变。


## M4.2 独立清洗工具（2026-11-17）

开发人员：李磊（lilei）。prepare_data.py 读取个人 manifest.csv 与独立 cleaning_plan.csv；整批预检字段、owner、raw 路径、ID 唯一性（含 Windows 大小写）、操作、时间和理由后再写出。同一 raw 路径不允许挂多个 ID，所有裁剪继承同一 manifest 的 split，不生成或改写划分。原始文件始终只读，输出及已记录 clean_id 拒绝覆盖。

trim_resize 使用 start_s <= frame_idx/fps < end_s，源 FPS、宽 640、复用 video_io 等比例缩放与偶数尺寸处理；实际解码全片并核对输出帧数、尺寸和 FPS 后才标 completed。copy 全片字节复制，保留源扩展名及尺寸（AVI 不伪装成 MP4），因此是 roadmap 通用 clean/<id>.mp4 命名对原样复制的明确例外；trim_resize 仍固定 MP4。exclude 仅记 excluded，不生成视频或删除原片，未测量值留空。计划理由由人工填写，仅用于素材质量及准备/结束阶段，工具要求非空但不能自动判断理由是否真实，不得以算法效果筛除困难样本。

cleaning_log.csv 以 UTF-8 BOM 追加，每条含 operator 和实际 FPS/尺寸/帧数，绝不使用 manifest 的预计值替代测量。处理中异常写 failed 并停止后续项目；已完成项目和失败部分产物保留，失败 ID 也拒绝自动重用。failed 行的 output_frames 为已提交 writer 的帧数，不能当作核验成功的完整视频；copy 在复制/核验失败时不声称已完成的帧数。程序错误保留 traceback，资源在 finally 中释放。预检失败不创建输出或日志。

9 项新增测试＋既有 51 项全量通过；证据 .local/m42-20261117-160015/。未修改 X 主责组件、模板、指南或 README；未生成个人数据、标签或正式指标，未提交/推送。

M4.2 提交前复核（2026-11-17）：Codex 对照契约审查实现、9 项新增测试和文档，未发现阻塞本次提交的问题；重新执行全量 60 项 unittest、pip check、默认环境 API 检查及 prepare_data.py --help，全部通过。证据另存 .local/m42-precommit-20261117-160257/，旧报告保留。未修改依赖或环境，未新增实拍、GUI、第二台 Windows 或学生本人验收。


## M5.1 独立评估与批次汇总（2026-11-17）

开发人员：李磊（lilei）。evaluate.py 提供 --run/--labels/可选 --bbox-gt 与 --aggregate；不依赖 plots/widgets/overlay。单次生成 summary.json，批次读取直接子目录的 summary.json 生成 aggregate.json，已有目标文件拒绝覆盖。没有实现或修改徐文杰主责文件。

评估前检查 completed＋eof、视频输入、student/task、显式 variant、配置预热、首框/ROI、连续完整预测及时间戳、标签全片覆盖与 clean_id、无 reset/reset_cancelled/quit、实际控件值。读取源视频并按相同缩放检查坐标尺寸/帧数/FPS，实际解码 annotated 视频，不能仅信任元数据帧数。当前 motion_diagnostic/evaluation_eligible=false 明确拒绝；--eval 保持原有拒绝，不能用本轮 variant 接入绕开控件依赖。

准确率/召回/3×5 混淆矩阵仅排除固定起始预热及 UNSCORABLE，后续 UNKNOWN/LOST 计错。API 失败率以非空 tracker_ok 为分母，框无效比例以全部帧为分母；均不是定位准确率。可见抽查框独立评分，跟踪失败 IoU=0，不可见框单独计数。算法 FPS=1000×有效计时帧数/总 processing_ms，首帧排除。保留各项分子/分母、宏平均参与类别数、预热/不可评分及其重叠的计数；零分母为 null，JSON 不写 NaN。

批次按 student/task/variant 隔离，按视频、场景＋split、总体输出；用充分统计量累加重算总体率和 FPS，拒绝重复视频、缺 summary 或不一致计数。总体包含批次提供的全部 split，并明确提示应选场景＋split 查看测试集结果。场景/split 只关联个人 manifest/cleaning_log；缺关联时为 null 并警告，矛盾关联报错，不猜文件名。批次功能不等同于 M5.4 的成对评分集合/冻结配置及划分泄漏审计。

14 项新增测试＋60 项回归全部通过，证据 .local/m51-20261117-160540/。所有新视频、标签、抽查框和指标均为临时 synthetic 软件 fixture，自动清理；没有个人实拍或人工真值。完整课程实验、绘图、控件联调及第二台机器仍待完成，未提交或推送。


M5.1 提交前复核（2026-11-17）：Codex 对照契约复核评估实现、variant 接入、14 项新增测试和文档，未发现阻塞本次提交的问题；重新执行全量 74 项 unittest、pip check、默认环境 API 检查及 evaluate.py/main.py --help，全部通过。证据另存 .local/m51-precommit-20261117-161408/，保留旧报告。未修改依赖或环境，未新增实拍、学生本人或第二台 Windows 验收。

## baseline/improved 配置与 M5.4 自动检查（2026-11-17）

开发人员：李磊（lilei）。main.variant_config 复用完整配置校验，先校验 improved 的 window_s＋confirm_s 共同预热预算，再复制字典并仅覆盖 baseline 的 ema_alpha=1.0、confirm_s=0.0。两份默认 JSON 不改值，不创建未经实拍调参的“已冻结”个人配置。

evaluate.py --audit 要求 --student 与 --frozen-config（保留的 improved JSON），读取批次直接子目录的 run/summary，重读预测/真值并实际解码源和输出视频。拒绝诊断、不完整、交互重置、未知来源、非本人任务或 tune 运行；复算结果必须与 summary 全部字段一致。存在 aggregate.json 时也必须与重新汇总结果一致。

每个测试 clean_id 必须恰有 baseline/improved 两次运行，覆盖 cleaning_log 的全部 completed 测试素材；配置须分别等于冻结配置及其 baseline 派生值。成对比较输入路径、ROI、尺寸、FPS、全片动作真值、实际评分帧索引及抽查框，防止相同分母掩盖不同评分集合。输出 audit.json 含逐视频评分索引、配置和数据表 SHA-256、按场景/总体的计数汇总、实际配对数及是否达到计划 7 对。已有报告拒绝覆盖。

检查整个个人 manifest 的 raw_id、owner、split、原片路径及内容 SHA-256；同一路径或完全相同内容跨 tune/test 即拒绝。clean 继承 raw 的划分，重复 clean_id、失败清洗或未知 raw_id 拒绝。原片必须可读；不会根据文件名猜场景。自动检查不能发现所有重新编码/裁剪的同源片段，也不能证明冻结发生于测试之前或人工只在 tune 调参，这些仍需人工记录核验。

证据 .local/m54-20261117-161711/：82 项 unittest（新增 8 项）、pip check、默认环境 API、main.py/evaluate.py --help、git diff --check 通过。测试均为临时 synthetic fixture，无个人课程素材、真值或正式指标；没有改动 X 主责文件，没有提交或推送。

M5.4 自动检查提交前复核（2026-11-17）：Codex 审查配置派生、成对审计、8 项新增测试及文档边界，未发现阻塞本次提交的问题；重新执行全量 82 项 unittest、pip check、默认环境 API 检查及 main.py/evaluate.py --help，全部通过。证据另存 .local/m54-precommit-20261117-162314/，保留旧报告。未修改依赖或环境，未新增实拍、学生本人或第二台 Windows 验收。

M2.3-CORE 提交前复核（2026-11-18）：Codex 复核重选/取消逻辑、5 项新增测试和文档边界，未发现阻塞本次提交的问题；重新执行全量 87 项 unittest、pip check、默认环境 API 与 main.py --help，全部通过。证据另存 .local/m23-precommit-20261118-203342/，旧报告保留。没有新增原生 R、实拍、控件或第二台 Windows 验收。

## PR #3 审查修复（2026-11-23）

开发人员：李磊（lilei）。PR3-REVIEW-FIX 状态 DONE，基于 PR #3 的 e6c8d70；仅表示本轮软件修复和自动验证完成。原 #2/#3 的组件与接入提交保留作者，overlay/record/README/采集指南的修复是用户明确授权的协作完善，不改变徐文杰主责。

修复 main 的 processing_ms 计时终点，使 tracker、motion、control 全部纳入；overlay 显示当前帧 ALG FPS，首帧和零耗时不显示速率，源时间戳与写出帧率保持不变。record 对断流报错并释放资源，非空部分录像保留、零帧文件清理，不追加成功 manifest；正常到时及主动停止仍保存。另校验有限正时长、实际帧尺寸，并显式请求 30 FPS，实际采集率仍单独测量。

验证：202 项 unittest 全部通过（新增 6 项，另修订断流和正常完成的既有断言）；pip check、默认双 tracker API、编码/绘图、main.py/record.py --help 和 git diff --check 通过。证据为本修复工作树 .local/pr3-fix-tests.txt、pr3-fix-environment.json 及同前缀日志。全部新素材为 synthetic/mock，未新增摄像头、原生 GUI、实拍手部、学生本人或第二台 Windows 验收。

前文诊断版段落保留历史阶段事实；本分支继承 #3 后已提供 interactive_control 与视频 --eval，不再适用 control_value 留空、组件缺失的旧描述。完整实拍与课程交付仍待单独验收。

## PR #5 审查修复（2026-11-24）

开发人员：李磊（lilei）。PR5-REVIEW-FIX 状态 DONE。复核 PR #5 的 M3.2/M3.3/M5.2 进度同步，修复两个不合法的 DONE（协作完善）状态，将协作说明移入产物栏；更新过期顶部摘要，并明确 M6.4 仍待 evaluate/plots 接入及完整控件原生 GUI 等验收。保留历史测试记录与徐文杰原贡献，不改业务代码。

Codex 在本机现有环境执行全量 unittest：202 项通过，包含两种真实 tracker 的成对重跑、元数据与输出完整性验证；逐文件确认 widgets/overlay/plots/record/control_integration 为 31/24/24/25/11 项；31 行里程碑的六列结构与四种状态精确校验通过，git diff --check 通过。证据：修复工作树 .local/pr5-review-tests-20261124.txt。仅 synthetic/mock 软件验证，未新增实拍、原生 GUI、第二台 Windows、正式实验或学生本人验收。

## HIK 摄像头基础检测（2026-11-23）

开发人员：李磊（lilei）。摄像头基础读帧检查 DONE：Windows 识别 HIK 2K Camera 为 OK；DirectShow 枚举索引 1，已有环境脚本使用 dshow 成功读取 5 帧 640×480 彩色图像。证据 `.local/hik-camera-20261123-1045/`，详情见 environment.md。设备报告 FPS=0.0，未测持续帧率或 2K 输出。仅基础设备检测，不改变 M1.2、个人数据或完整产品验收的 BLOCKED_EXTERNAL 状态；未修改业务代码。

## P0 完成与验收（2026-11-24）

开发人员：李磊（lilei）。P0-SYNC、P0-EVAL-PLOTS、P0-GUI、P0-REAL-SHORT 均为 DONE，仅指本轮约定的四项工作，不表示课程整体验收完成。

- 同步：主工作区从 644bdc7 快进至 0de146b；三份 HIK 记录与远端新增内容合并保留，stash 和 .local/p0-hik-before-sync.patch 保留备份，没有改写历史。
- 评估：evaluate.py 单次 --run 在完整校验后调用既有 plots，生成 summary.json、confusion.png、feature_curve.png；3×5 原计数、源时间、缺失特征断线和当前任务阈值直接传递。先在临时目录生成全部文件，再独占创建目标，summary 最后发布；异常清理本次新建文件，不覆盖已有图表。aggregate/audit 及内部数值接口保持原用途。
- 回归：205 项 unittest 通过，新增 3 项覆盖两任务计数/特征/阈值与 PNG 解码、绘图失败清理重试、已有图表保护；旧 CLI 测试更新为要求图表。依赖/API、编码/绘图、CLI help 与差异检查通过，未改依赖或 X 主责实现。
- 原生 GUI：两任务实际操作 ROI 确认、R 取消/确认、Q；KCF 339 帧、CSRT 303 帧；两个 --eval 运行按 R 后继续至自然 EOF，各 240 帧且零事件。首次取消为 0 帧 interrupted/roi_cancelled。CSV 与逐帧解码一致，重选后 UNKNOWN、控件值保持及 STILL/UNKNOWN 冻结检查通过。LOST 路径沿用自动回归，不冒称本轮 GUI 触发 LOST。
- 实拍：用户配合 HIK dshow 索引 1 录制横移与远近，各约 20 秒、597/600 帧；原片 SHA-256 前后一致。按画面准备阶段裁去前 2 秒，保留所有后续片段，输出 537/540 帧。初次大框出现背景/脸部漂移，保留结果；掌部 ROI 在同素材复验，抽查帧 90/240/390/530 观察跟随、尺度变化和控件响应。配置默认值未调参，没有生成真值或准确率。

证据集中于 .local/p0-20261124/，个人原片/清洗/运行在被忽略的 data/lilei 与 results/lilei。用户只参与本轮出镜动作；Codex 执行选框、UI、文件核对和验收，不记为学生独立完成全部验收。CSRT 为李磊共享框架检查，不计徐文杰个人实验。原命令 condition=simple，经画面核对房间背景后在 manifest 更正为 clutter，并追加更正原因；两次选框结果均保留，不能据效果删样本。

## PR #6 阈值审查（2026-11-26）

开发人员：李磊（lilei）。M2.1/M5.2 联调审查：保留徐文杰的 CSRT 调参提交，修正默认阈值回归使用的配置，并同步路线图。在当前 main 合并候选上执行 205 项 unittest、pip check 和双 tracker API 检查，均通过（全量日志见 .local/pr6-final-tests.log）。AI 辅助：Codex 审查、修改、验证及发布；未独立复跑作者个人实验，未记录人工验收。
