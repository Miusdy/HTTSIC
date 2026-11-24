# 功能与实机验收记录

更新日期：2026-11-17（Asia/Shanghai）。开发人员：李磊（lilei）。验证由 Codex 执行，未记录学生本人验收。以下分阶段保留历史证据；当前状态以文末 M6.2 当前验收表为准，前文为历史记录。所有素材及数值样例均为 synthetic，没有使用真实手部视频或生成课程实验结果。

## 实现与输出边界

- main.py 为入口；tracking.py 管 KCF/CSRT 创建、ROI 校验和初始化；video_io.py 管输入、时间戳、缩放、writer 和解码核验。
- 视频时间为 frame_idx/fps；有效元数据 FPS 优先，缺失时才用 --fps。摄像头在 read 后立即取单调时钟，以首帧为零；报告 FPS 仅用于播放，缺失时使用 30 FPS 播放默认值，无自动后端重试。
- 宽度取配置偶数值，按比例计算整数高度；高度为奇数时在底部复制一行满足编码尺寸，不将图像拉伸到任意高宽。ROI 使用实际输出坐标，mirror=true 拒绝。
- 画面只绘制 M1 框与诊断文字 INIT/TRACKING/LOST；复制后绘制，原帧交给 tracker。TRACKING 只表示 API 成功且框有效，不表示定位正确；没有 LEFT/RIGHT 等动作标签。
- raw_boxes.csv 为 UTF-8 BOM，包含 frame_idx、timestamp_s、tracker_ok、bbox_valid、x/y/w/h、area；首帧 tracker_ok 留空，失败观测的框与面积留空。bbox_valid 独立记录框几何有效性，不能用它代替 tracker_ok。
- tracked.mp4（配置 MJPG/.avi 时为 tracked.avi）一处理帧写一帧，正常 EOF/Q 后关闭再逐帧读回核对数量、尺寸和 FPS。m1_run.json 记录参数、ROI、计数和结束状态；视频 Q 为 interrupted/quit，首次取消为 interrupted/roi_cancelled，输入/writer 等失败为 failed，键盘中断为 interrupted。
- 以上是 M1 诊断输出，不能交给正式 evaluate。M2.1 的 MotionJudge 和 M3.1 的独立存储模块后续已实现并验证，见后文；主循环中的动作/控件/R 和 M3 存储接入仍待实现，当前 --eval 明确报错。没有接管 X 的 overlay/widgets/plots。

## 已执行的软件验证

```powershell
. .\.local\use-environment.ps1
& $ProjectPython -c "import sys, site; print(sys.executable); print(site.getusersitepackages())"
& $ProjectPython -m pip check
& $ProjectPython scripts/check_environment.py
& $ProjectPython main.py --help
& $ProjectPython -m unittest discover -s tests -v
```

环境：Windows 11 x64，CPython 3.14.10，cv2 4.14.0；精确包版本见 requirements.txt。开发阶段测试日志：`.local/m1-20261116/unittest.txt`，15 项全部通过（1.578 秒，仅测试运行时长，不是算法性能指标）。用户授权提交后的复核日志：`.local/m1-precommit-tests-20261116.txt`，同样 15 项通过（1.526 秒）；另存默认环境报告 `.local/m1-precommit-environment-20261116.json`，pip check 与双 tracker 检查通过。

| 检查 | 实际结果 |
|---|---|
| KCF / CSRT 真 API、headless | 各处理 12 帧 synthetic 横移纹理方块，12 行框记录、12 帧输出解码，15 FPS，索引 0–11 连续 |
| 首帧与视频时钟 | init 返回 None 正常；首帧不调用 update；每帧时间为 i/15；--fps 99 不覆盖有效 15 FPS |
| 编码及 CLI 进程 | mp4v/MP4 与 MJPG/AVI 读回通过，支持空格路径；subprocess CLI 退出码 0 |
| API 失败/无效框/恢复 | 注入 false、零宽、NaN 框；保留全部帧，观测留空，区分 API 与框有效性；后续有效框可继续记录 |
| I/O 错误 | 输入打不开、writer 打不开均报错并记录 failed；已打开输入被释放 |
| EOF 与中断 | 自然 EOF completed；模拟 Q 提前结束 interrupted；KeyboardInterrupt 保留初始一帧可读输出并释放资源；意外 TypeError 不被吞掉 |
| 参数与保护 | 缺输入/互斥冲突、非法 FPS、摄像头专属参数错用、headless 缺 ROI、越界 ROI、mirror=true 被拒绝；非空输出目录及其旧文件保持原样 |
| 图像与摄像头时钟 | 框绘制不污染 tracker 输入；奇数高度只补底行；模拟摄像头时间来自单调时钟、断流报错，无重连 |

自动测试用 TemporaryDirectory 创建、清理 synthetic 视频。失败注入与摄像头时钟使用 mock；两种 tracker 和视频编解码使用真实 OpenCV。模拟测试不能代替真实设备/实拍有效性。

## 原生 Windows GUI 验证

使用 tests/test_pipeline.py 的 write_synthetic 生成 `.local/m1-20261116/synthetic gui.avi`（1800 帧，640×480，15 FPS，纹理方块循环横移）。该文件只用于软件操作验证。实际命令：

```powershell
& $ProjectPython main.py --task kcf --student lilei --video '.local/m1-20261116/synthetic gui.avi' --out .local/m1-20261116/gui-kcf
& $ProjectPython main.py --task csrt --student lilei --video '.local/m1-20261116/synthetic gui.avi' --out .local/m1-20261116/gui-cancel
& $ProjectPython main.py --task csrt --student lilei --video '.local/m1-20261116/synthetic gui.avi' --roi 180 140 120 120 --out .local/m1-20261116/gui-csrt
```

| 操作 | 观察和持久证据 |
|---|---|
| KCF 手动 ROI → Enter → Q | 实际选中 [180,141,120,120]；观察到绿色跟踪框；258 帧后退出，CSV 与解码帧数均为 258；gui-kcf/m1_run.json 为 interrupted/quit |
| CSRT 首次 ROI → Esc | 取消正常结束，零处理帧，没有假完整视频；gui-cancel/m1_run.json 为 interrupted/roi_cancelled |
| CSRT 显式 ROI → Q | 实际窗口显示 CSRT 框；493 帧后退出，CSV 与解码帧数均为 493；gui-csrt/m1_run.json 为 interrupted/quit |

操作由 Computer Use 的 @oai/sky 实际注入并观察窗口，命令进程均退出码 0。Q 首次被中文输入法截获，随后 Shift 切英文释放 q 并退出；后续应先切英文输入。不是学生本人操作，也不将合成方块的跟踪或尺度漂移作为手部识别证据。原始视频、结果和测试日志均在被 Git 忽略的 .local 中，旧环境证据未覆盖。

## 待验收与复现入口

| 项目 | 状态 | 所缺条件 |
|---|---|---|
| M1.1 软件最小跟踪 | DONE | 原生显示与 ROI/Q 通过；真实摄像头业务路径另需现场验证 |
| M1.2 真实横移/远近短片 | BLOCKED_EXTERNAL | 用户明确没有短片；待李磊提供本人素材用于共享框架验证，不生成徐文杰个人成果 |
| M1.3 synthetic 读写闭环 | DONE | 两种 task、CSV/视频数量和时间戳已有证据 |
| 第二台 Windows / 徐文杰设备 | BLOCKED_EXTERNAL | 用户报告摄像头不可用、暂未调整；准确解释器信息仍待提供 |
| M2.1 动作核心与配置 | DONE | 提交复核共 19 项新增测试及 15 项既有回归通过，见文末 |
| M2.3/M2.4 R、动作与控件集成 | BLOCKED_EXTERNAL | X 的 widgets/overlay 与真实短片待交接；本轮未实现 R 或控件调用 |

已有摄像头时可从项目根目录启动（会保存诊断视频，输出目录必须新建或为空）：

```powershell
. .\.local\use-environment.ps1
& $ProjectPython main.py --task kcf --student lilei --camera 0 --out results/lilei/m1_camera_01
```

首帧拖拽 ROI 后 Enter，Esc 可取消；跟踪时切英文后按 Q 退出。该命令是待现场验收入口，本轮未将其记为已执行。获得真实短片后，用 --video 替代 --camera；自动回放再加 --no-display 和实际 ROI 四个整数。raw_boxes.csv 的横向中心 `(x+w/2)` 与面积 `w*h` 可供 M1.2 检查原始框曲线，面积不代表厘米距离。

已知 I/O 限制：OpenCV read=false 在没有可信帧数元数据时不能可靠区分解码失败与 EOF；当前有总帧数时拒绝提前结束，缺失时按后端结束信号收尾。因此 M1 诊断输出不作正式完整性证明，M3/M5 还需按正式帧契约验收。

## M2.1 动作核心与配置验收（2026-11-16）

开发人员：李磊（lilei）。Codex 编写、复核并执行自动验证；未记录学生本人验收。所有新增动作样例均为 synthetic 数值序列，不是人工真值或实拍实验。

开发阶段执行 `-m unittest discover -s tests -v`：33 项通过，其中 tests/test_motion.py 为 18 项（含子用例），原 tests/test_pipeline.py 为 15 项。开发日志 `.local/m21-20261116-114226/unittest.txt`；环境、pip check、main.py --help 与完整命令输出见同目录 verification.txt、environment.json，均成功。没有重复 GUI/摄像头实测或修改依赖。

提交复核补充第 19 项动作/配置测试，覆盖两类默认十进制阈值的正负方向及内外边界：修复前 3 个等阈值子用例失败，修复后全量 34 项通过。特征绝对值与阈值比较使用 1e-12 的绝对舍入容差，避免 0.020000000000000018、0.08000000000000007 等浮点残差触发动作；返回特征不做舍入，偏离阈值 1e-8 的有效变化仍正常分类。最新证据 `.local/m21-precommit-20261116-114547/unittest.txt`；同目录 environment.json、verification.txt 记录环境/CLI 复核，均通过。

| 验证内容 | 实际结果 |
|---|---|
| 特征与阈值 | KCF 使用归一化中心窗口差；CSRT 使用窗口面积比；正负/静止/等于阈值、框宽影响中心与同面积异形框均通过 |
| EMA 与时间参考 | 对原始中心/面积先平滑；不规则时间取窗口边界前最近样本；长序列裁剪历史；长间隔使用最近可用旧样本 |
| 预热与确认 | 首帧及不足窗口 UNKNOWN；首次 ready 从 STILL 开始，confirm_s=0 当帧生效；短反向打断确认计时，持续反向及停止正常确认 |
| 重置与恢复 | reset 清空 EMA/历史/候选计时/已确认状态；None、零/负尺寸、NaN/Inf 框返回 LOST；恢复后重新 UNKNOWN，旧方向不残留 |
| CSRT 滑动面积 | 增大后固定面积可回 STILL，不永久比较初始面积 |
| 配置与入口 | 两份默认配置、显式空格路径、两种编码组合通过；缺项、多项、错误类型、非有限值、非法范围、预热不足均拒绝；错误配置不打开输入、不创建输出目录 |
| 既有闭环 | 原 15 项测试继续通过，包含真实 KCF/CSRT API、两种编码及 synthetic CSV/视频帧数一致性；不表示动作已接入该闭环 |

配置约束：resize_width 为不小于 2 的偶整数，mirror 必须 false；window_s、eval_warmup_s、两种阈值、两种速度均为正的有限数，0＜ema_alpha≤1，confirm_s≥0；数字字段不接受布尔值或字符串。eval_warmup_s≥window_s＋confirm_s；默认 0.3＋0.1 与 0.4 的浮点舍入不误拒绝。时间比较仅吸收 1e-12 秒的浮点舍入误差。

M2.3 调用交接：`MotionJudge(task, config).update(bbox, timestamp_s, frame_width)` 返回 state/feature/ready；首帧必须播种历史。tracker API 失败时传 None（即使返回了看似有效的框），或调用 reset 并由主循环输出 LOST；不能把 API 成功等同定位正确。时间戳非负且同一历史内不倒退，reset 后可开始新时间序列。R 成功/取消都需重置判断历史及控制 dt，控件冻结、控件值保留和 ROI 暂停时间排除由后续主循环集成负责。baseline 配置覆盖、正式输出和实拍效果均未在本轮实现或验收。

## M3.1 独立结果保存验收（2026-11-17）

开发人员：李磊（lilei）。Codex 实现 result_io.py 和 tests/test_result_io.py，执行自动检查；未记录学生本人验收。main.py 仍为 M1 入口，本轮不接管 X 的组件，不扩展到 M3.2/M3.3 的主流程集成验收。

实际执行 `-m unittest discover -s tests -v`：45 项通过（34 项既有＋11 项存储测试）；pip check、默认环境检查与 main.py --help 成功。证据另存 `.local/m31-20261117-102014/` 的 unittest.txt、pip-check.txt、environment.json、environment.txt、help.txt。没有重复 GUI/摄像头操作。所有视频为临时 synthetic 图像，测试结束自动清理；注入的状态、控件值和处理时间仅验证存储，不能作为算法性能、手部真值或课程指标。

| 检查 | 实际结果 |
|---|---|
| CSV 与视频成对保存 | 两任务各用一种编码，mp4v/MP4 和 MJPG/AVI 实际写入并读回 5 帧；对应 5 行预测、0 起连续索引、0.1 秒间隔和实际尺寸；空格路径通过 |
| 首帧、LOST 与恢复 | 首帧 tracker_ok/processing_ms 为空；API 失败与框无效分开记录；LOST 框/特征为空，恢复 UNKNOWN；布尔 flags 写为 0/1 |
| 元信息 | 配置深复制、ROI、源 FPS、写出尺寸/FPS/codec、Python/OpenCV/NumPy/Windows/CPU、时间、Git HEAD/dirty；Git 不可用为 null；中文保留，NaN/Inf 转 JSON null |
| 事件 | reset 含新 ROI；reset_cancelled/quit 的 ROI 留空；同帧可多个事件；无事件仍有 BOM 与表头；错误事件及未处理帧引用拒绝 |
| 输入一致性 | 缺失/重复索引、倒退时间、非法首帧/状态/框/特征/耗时、尺寸不符均拒绝，校验先于写入 |
| 输出保护和结束状态 | 非空目录保持原样；零帧不能 completed；视频 quit 不能 completed；模拟摄像头 quit 可 completed；未显式 finish 为 interrupted/not_finalized |
| 故障释放 | writer 打开/写入失败、解码不匹配均报错；TypeError 与 KeyboardInterrupt 向上传播；资源关闭、状态落盘；异常前已有 1 帧可实际解码 |

交接接口（库模块，无独立 CLI）：

- `make_run_metadata(student=..., task=..., config=..., video=...或camera=...)` 建立运行快照；传入最终生效配置，不在存储层决定 baseline 覆盖。
- 在 `with ResultWriter(output, metadata) as result:` 内打开输入和初始化 ROI，更新 `result.report['initial_roi']`、`source_fps` 等实际元信息，再 `open_video((width, height), fps)`。取消首帧 ROI 可直接 `finish('interrupted', 'roi_cancelled')`，保留空 CSV，不制造视频。
- `write_frame(row, canvas)` 要求完整 PREDICTION_FIELDS，未知值用 None；canvas 是上层已绘制的 BGR uint8 副本。存储层不产生动作、控件值或性能耗时，不绘制、不接触 tracker。
- 已保存当前帧后调用 `write_event(frame_idx, timestamp_s, event, roi=None)`；上层负责真实事件发生顺序和源时间。`finish(status, stop_reason)` 释放文件并逐帧解码，之后不能继续写入。
- EOF 的真实性由输入主循环判断，存储层不能单独证明源片已完整读取；写出错误可能留下部分 CSV/视频，但不会被标为完整。M3.3/M5 仍须核对源帧完整性。run.json 通过临时文件替换，运行中记录的 processed_frames 在结束时更新，不提供断电恢复承诺。

剩余边界：M2.3 的真实动作/控件/overlay/R 集成、M3.2 的业务生命周期与 M3.3 的同源同 ROI 重跑尚待完成；没有正式评估运行、实拍验收或第二台 Windows 结论。

提交前复核：2026-11-17 用户授权检查后提交；Codex 重新执行 45 项 unittest，全部通过，pip check、默认环境检查与 --help 也通过。新证据 `.local/m31-precommit-20261117-102304/`；没有新增实拍、GUI 或人工验收结论。

## M3.2 诊断主流程与生命周期（2026-11-17）

开发人员：李磊（lilei）。已完成 M3.2 不依赖 X 的动作状态、异常/退出、ROI、生效配置和版本接入，记为 M3.2-CORE DONE；M3.2 完整控件输出仍 BLOCKED_EXTERNAL。新增 4 项针对性测试，并将原 pipeline 测试迁移到 M3 输出、增强原用例断言；全量 49 项通过（19 motion/config＋18 pipeline＋12 result_io）。证据 `.local/m32-20261117-103006/` 包含 unittest.txt、environment.json、environment.txt、pip-check.txt、help.txt；环境检查、pip check 和 --help 均成功。

| 验证内容 | 实际结果 |
|---|---|
| 实际 tracker 到保存模块 | KCF/CSRT 真实 API 各处理 12 帧 synthetic 视频，predictions/annotated 解码均为 12，索引与源时间不变；MP4/AVI 和 CLI 子进程通过 |
| 实际 judge 到保存模块 | 注入移动/增面积框、使用真实 MotionJudge，得到 RIGHT/APPROACH；第 7 帧注入 API 失败得到 LOST，第 8 帧恢复后 UNKNOWN，框/特征留空规则正确 |
| 元信息与 ROI | 保存实际初始 ROI、完整生效配置、源 FPS/尺寸/后端、软件版本与 Git 信息；tracker 初始化或 writer 打开失败仍保留已确认 ROI；首次 ROI 取消为 null |
| 运行结束 | 自然 EOF 为 completed/eof；模拟 Q 为 interrupted/quit 并有 quit 事件；首次取消为 interrupted/roi_cancelled、空事件表且无伪视频；模拟摄像头 Q 为 completed，断流为 failed |
| 异常可追溯 | 输入打开、tracker 初始化、writer 打开、帧处理、读帧、输出校验等阶段通过 phase/failure_phase 区分；保存 error_type/error_message/finished_at；TypeError 与 KeyboardInterrupt 仍向上传播，已打开资源释放 |
| 处理耗时 | perf_counter 仅包围 update、框有效性检查和 judge；注入计时验证逐帧 2ms 的计算路径，首帧不计；该 2ms 是测试输入，不是实测性能 |
| 缺控件的明确边界 | run.json 写 output_profile=motion_diagnostic、control_available=false、evaluation_eligible=false、pending_components 和 processing_scope；每行 control_value 为空，诊断档案拒绝伪填控件值；常规 ResultWriter 仍要求有限的真实控件值 |

新入口的输出替换原 M1 文件名，保留原始 x/y/w/h（可复算 area）并增加实际 state/feature。历史目录不改动，不维护两套重复写出逻辑。现有最小框/文字绘制仍在原始帧副本上，诊断文字改为实际状态；没有实现 X 的 overlay/widgets，没有 R 重选或控件更新。GUI 分支通过模拟测试，未在本轮重新做原生 Windows GUI 验收；不将旧 M1 GUI 证据视为新版本已实测。

当前输出不是正式评估结果：evaluation_eligible=false 即使 status=completed 也不能进入正式评估。后续 evaluate 必须拒绝该标记/诊断 profile，不得只看 completed；processing_scope=tracker_update_and_motion 不包含控件耗时，不能用于完整算法 FPS。控件到位后主循环须写实际控制值、加入 control 计时、完整 overlay 与 R 生命周期，之后再验收正式输出；不能仅修改元信息标记绕过集成。

run.json 的 phase 表示当前操作，最终为 finished；异常保留 failure_phase 和错误类型/消息。因错误中断的输出保留实际成功写入计数，decoded_output_frames 未核验时为 null；不冒充完整运行。非空目录、非法配置仍在输入读取前拒绝；磁盘不可写时无法保证错误报告落盘，底层异常继续传播。没有真实手部、人工真值、课程指标或第二台 Windows 结论。

M3.2 提交前复核（2026-11-17）：49 项测试、pip check、默认环境检查及 --help 再次通过，日志另存 `.local/m32-precommit-20261117-103241/`。未重做实拍、GUI 或第二台 Windows 验收，完整控件集成仍为外部依赖。

## M3.3 同源同 ROI 诊断重跑（2026-11-17）

开发人员：李磊（lilei）。Codex 新增并执行 2 项 pipeline 回归测试，未记录学生本人验收。M3.3-CORE DONE；完整 M3.3 因缺少 widgets/overlay/R 集成仍为 BLOCKED_EXTERNAL。未修改业务模块、X 组件或配置默认值。

实际执行：`-m unittest discover -s tests -v` 共 51 项通过（19 motion/config＋20 pipeline＋12 result_io）；pip check、默认环境 API 检查及 `main.py --help` 通过。证据 `.local/m33-20261117-103641/`：unittest.txt、python.txt、pip-check.txt、environment.json、environment.txt、help.txt。

- 同源重跑：临时生成明确标识 synthetic 的 18 帧 MJPG 源视频，请求 29.97 FPS，实际逐帧解码源片确认数量，按读取到的 FPS 校验时间；KCF/mp4v 和 CSRT/MJPG 各在两个独立 CLI 进程运行。CSRT 同样归属 lilei 的共享框架验证，不生成徐文杰个人成果。
- ROI 与坐标：配置宽度 320，输出为 320×240；首帧 `(90,70,60,60)` 对应原 640×480 素材中的 `(180,140,120,120)`。第二次从首次 run.json 读取实际 ROI 和配置重跑；验证首框保存值、全部框有效标志，以及两次逐帧 x/y/w/h 一致。该坐标检查不代表手部定位准确率。
- 帧与时间：每次 predictions 索引均为 0～17，时间为 frame_idx/source_fps（12 位小数断言）；报告计数、CSV 行数及独立逐帧解码的视频数量均为 18，输出每帧尺寸为 320×240。源片 SHA-256 前后不变。
- 可复现字段：逐行比较除 processing_ms 外的所有预测字段，数值绝对容差 1e-9，状态/标志/空值精确相等；不要求实际处理耗时、开始/结束墙钟时间或压缩文件字节一致。每次自然 EOF、空事件表有表头、evaluation_eligible=false，control_value 为空。
- 防覆盖：对已完成的真实输出目录再调用入口，确认在打开输入前拒绝，run.json、predictions.csv、events.csv、annotated.mp4 文件集合及 SHA-256 全部不变。原有非空目录用户文件保护测试同时通过。

所有测试素材/运行结果均在 TemporaryDirectory 中自动清理，持久日志仅存于被忽略的 .local。没有实拍样本、人工真值、正式指标或真实性能结论；没有重新进行 GUI、摄像头、第二台 Windows 或学生本人验收。X 组件接入后仍需对实际 control_value、control 耗时、overlay 与 R 生命周期重新验收完整输出，不能仅去掉诊断标记。

M3.3 提交前复核（2026-11-17）：51 项 unittest、pip check、默认环境 API 检查和 main.py --help 再次通过；证据另存 `.local/m33-precommit-20261117-103912/`。未改变依赖或环境，未新增实拍、GUI、第二台 Windows 或学生本人验收。

## M4.2 清洗工具软件验收（2026-11-17）

开发人员：李磊（lilei）。Codex 实际执行验证，未记录李磊本人验收。M4.2 DONE；M4 整体及个人 raw→clean→annotation 对应关系仍未完成。

命令：点源 `.local/use-environment.ps1` 后运行 `& $ProjectPython -m unittest discover -s tests -v`、`& $ProjectPython prepare_data.py --help`、`& $ProjectPython -m pip check`、默认环境检查。60 项测试通过（原 51＋新增 9），CLI/环境检查通过，证据 `.local/m42-20261117-160015/`（unittest.txt、help.txt、pip-check.txt、environment.json、environment.txt）。

- 临时 synthetic 源片为 80×60、10 FPS、10 帧 MJPG，各帧具有不同亮度；[0.2,0.5) 实际输出 3 帧 MP4，尺寸 640×480、FPS 10，并通过独立逐帧亮度检查验证取第 2、3、4 帧。
- 故意将 fixture manifest 的 FPS/帧数/宽度写成 999；日志仍记录真实读写值。copy 保留 .avi、80×60、10 帧且字节完全相同；exclude 仅记日志。原片前后字节一致。
- 非法时间/NaN/操作/缺理由/缺 raw_id、重复 clean_id（含大小写）、owner 不匹配、跨个人路径、绝对路径、同源多 ID、错误 CSV 表头在预检拒绝。
- 已记录 ID 和无日志的同名产物均拒绝覆盖；追加日志保持旧记录；不允许把实际日志当计划。空选区和超出实际片长记录 failed；writer 故障释放输入，核验阶段注入 TypeError 留 traceback，停止后续条目。

实际使用（待本人 manifest 和计划就绪）：

```powershell
. .\.local\use-environment.ps1
& $ProjectPython prepare_data.py --student lilei --plan data/lilei/cleaning_plan.csv
```

CSV 字段按 roadmap 5.2/5.3，manifest 路径相对仓库且须位于本人 raw 内。trim_resize 要求有限起止时间；copy 时间留空，保留源扩展名；exclude 可留空或填有效区间，但排除的是该计划项，不删除原片。所有 clean_id 必须非空且唯一。失败日志和部分输出保留供检查，不自动重跑覆盖；修正前应人工检查失败原因及产物。仅合成软件验证，没有实拍、人工真值、GUI、摄像头、第二台 Windows 或学生本人验收结论。

M4.2 提交前复核（2026-11-17）：Codex 对照契约审查实现、9 项新增测试和文档，未发现阻塞本次提交的问题；重新执行全量 60 项 unittest、pip check、默认环境 API 检查及 prepare_data.py --help，全部通过。证据另存 .local/m42-precommit-20261117-160257/，旧报告保留。未修改依赖或环境，未新增实拍、GUI、第二台 Windows 或学生本人验收。


## M5.1 评估软件验收（2026-11-17）

开发人员：李磊（lilei）。本轮由 Codex 执行，未记录学生本人手动验收。全部新素材和标签为临时 synthetic fixture，不是手部实拍、人工真值、个人正式实验或徐文杰个人成果。

| 验证 | 实际结果 |
|---|---|
| 手算指标 | 1 正确＋1 错误＋1 LOST＝1/3；失败列保留；后续 UNKNOWN 计错；缺类别/零分母为 null；预热与 UNSCORABLE 重叠不重复扣除 |
| 失败率与计时 | API 分母排除首帧；框无效比例独立；FPS 按总计时/帧数计算，零总耗时为 null |
| 抽查 IoU | 完全重合 1、不交 0、半幅平移 1/3、失败预测 0；不可见单计，重复框/不可见但有坐标报错 |
| 输入完整性 | 缺帧/重复帧、时间戳错位、非有限值、标签空洞/重叠/不完整/错 ID/错任务均拒绝 |
| 正式运行门槛 | 不完整、诊断、禁评、错误 owner/task/variant、缺控件、reset/取消 reset/quit 被拒绝；首框与保存 ROI 一致 |
| 实际视频核对 | 两种 task 的文件契约经真实 synthetic AVI 编解码通过；源视频/输出视频帧数不符均拒绝；不只读取 CAP_PROP_FRAME_COUNT |
| 数据来源 | manifest/cleaning_log 正确关联场景及 split；缺关联为 null＋警告，冲突路径拒绝 |
| 批次汇总 | 分组隔离 baseline/improved，保留场景＋split；不同长度的 1/3 与 1/1 合并为 2/4；不等计时按总耗时汇总；重复视频/缺 summary/错计数拒绝 |
| CLI 与保护 | evaluate.py/main.py --help 通过；单次 summary 与批次 aggregate JSON 可生成；拒绝覆盖已有 summary；本轮不产生图表 |
| variant | 两个 task 的 baseline 仅改 alpha/confirm，预热不变；主入口写出 variant 和生效配置，evaluation_eligible 仍为 false，--eval 仍拒绝 |

命令：点源本机配置后执行 `& $ProjectPython -m unittest discover -s tests -v`，74 项全部通过（原 60＋新增 14）；证据 .local/m51-20261117-160540/unittest.txt。同目录保存环境及两个 --help 日志。

使用接口（以下是待真实合格结果就绪后的命令格式，并非已完成课程实验）：

```powershell
& $ProjectPython evaluate.py --run results/lilei/<run_id> --labels data/lilei/annotations/<labels.csv> --bbox-gt data/lilei/annotations/<bbox_gt.csv>
& $ProjectPython evaluate.py --aggregate results/lilei/<batch_directory>
```

路径占位符需替换为实际路径；批次目录下直接放各运行目录。summary.json/aggregate.json 保留数值、计数和分组；没有 bbox-gt 时 IoU 分母为 0、值 null。若需重新评估，先人工保留/移走旧 summary，工具不会静默覆盖。plots 留给 M5.2；现有诊断运行不能正式评估，待 M2.3 完整控件与计时集成后再运行。正式 baseline/improved 的相同 ROI、共同评分集合、冻结配置及调参测试泄漏审计属于 M5.4，本轮未声称完成。


M5.1 提交前复核（2026-11-17）：Codex 对照契约复核评估实现、variant 接入、14 项新增测试和文档，未发现阻塞本次提交的问题；重新执行全量 74 项 unittest、pip check、默认环境 API 检查及 evaluate.py/main.py --help，全部通过。证据另存 .local/m51-precommit-20261117-161408/，保留旧报告。未修改依赖或环境，未新增实拍、学生本人或第二台 Windows 验收。

## M5.4 自动检查验收（2026-11-17）

开发人员：李磊（lilei）。Codex 执行 82 项 unittest，全通过（原 74＋新增 8）；证据 .local/m54-20261117-161711/unittest.txt。新增覆盖：完整配对与明确评分索引；同分母不同评分集合/真值；冻结参数和 ROI 漂移；篡改 summary/aggregate；缺少版本与漏测试视频；原片换名复制跨 split；自定义共同预热及配置不变性；CLI 必填参数和报告防覆盖。既有测试继续覆盖两任务、诊断拒绝、失败行和实际视频帧完整性。没有学生本人、实拍或第二台 Windows 验收。

使用方式（仅命令格式；目前没有真实合格结果，不能运行正式实验）：调参只用本人 tune 素材，确定后将 improved 配置另存为 data/lilei/frozen_kcf.json，保留调参记录及冻结时间证据。baseline 和 improved 都向 main.py 的 --config 传这同一文件，通过 --variant 选择版本，后者保存最终配置；同一视频两次复用首帧 ROI。不要将 baseline 派生快照作为 improved 源配置。当前 main.py 仍是诊断模式，--eval 限制待组件集成后解除。

待每次正式结果已有 summary.json，可在项目根目录执行：

```powershell
. .\.local\use-environment.ps1
& $ProjectPython evaluate.py --audit results/lilei/test_batch --student lilei --frozen-config data/lilei/frozen_kcf.json
```

批次直接子目录只放本人的 baseline/improved 测试结果；summary 中注释路径须仍可访问，整个个人 manifest/cleaning_log 和原片须保留。输出 audit.json；可以先运行 --aggregate，审计会核对已有 aggregate.json，否则在审计报告中直接提供重算汇总。已有 audit.json 不覆盖，重做时先自行保存旧证据。

automatic_checks_passed 仅表示所提供文件通过自动一致性检查；planned_test_count_met 单独表示是否达到 7 对。两者均不能替代个人 12 段采集、人工标注、调参历史/冻结先后、独立素材及真实手部效果验收。M5.4-AUTO DONE，M5.4 完整实验核验 BLOCKED_EXTERNAL。

M5.4 自动检查提交前复核（2026-11-17）：Codex 审查配置派生、成对审计、8 项新增测试及文档边界，未发现阻塞本次提交的问题；重新执行全量 82 项 unittest、pip check、默认环境 API 检查及 main.py/evaluate.py --help，全部通过。证据另存 .local/m54-precommit-20261117-162314/，保留旧报告。未修改依赖或环境，未新增实拍、学生本人或第二台 Windows 验收。


## M2.3-CORE 重选与取消的软件验收（2026-11-18）

开发人员：李磊（lilei）。当前行为以本节及 progress.md 为准；前文保留历史阶段记录。

- 显示模式支持 R/r，在已写出的当前帧上选择新 ROI，传入选择器的是原始画面的副本。成功后用未绘制的原帧重建 tracker，记录 reset 和新 ROI；取消保留原 tracker，记录 reset_cancelled，ROI 字段留空。initial_roi 始终保留首次选择。
- 两条路径均 reset 动作历史；下一次成功观测重新播种并输出 UNKNOWN。重选所在帧不重写、不重复 update，帧号和源时间保持连续。摄像头时间保留真实暂停间隔，但暂停不用于动作历史预热。异常重建不写成功 reset 事件，失败阶段为 tracker_reinit，资源释放并保留程序错误 traceback。
- 主循环显式检查非 eval 才响应 R；CLI --eval 仍因缺控件而拒绝。此处直接构造 eval 参数的测试只验证循环保护，不代表正式评估入口已开放。
- 证据：.local/m23-core-20261118-203208/。全量 87 项 unittest 通过（新增 5 项）。成功重选覆盖 KCF/CSRT 真 tracker、12 帧 synthetic 输入及实际输出解码；其余覆盖取消后旧方向清除、异常释放、eval 禁 R、两次摄像头暂停后的重新预热与时间不改写。GUI 按键/ROI 返回和摄像头序列使用 mock，无真实手部素材。
- 待验收：原生 Windows R 确认/取消、widgets/overlay 联调、控件值保持、暂停不计控制 dt 且下一帧 dt=0、真实短片。当前没有控制计算，不能将动作预热测试当作控制 dt 已实现。完整 M2.3 仍 BLOCKED_EXTERNAL，不记作学生本人验收。

M2.3-CORE 提交前复核（2026-11-18）：Codex 复核重选/取消逻辑、5 项新增测试和文档边界，未发现阻塞本次提交的问题；重新执行全量 87 项 unittest、pip check、默认环境 API 与 main.py --help，全部通过。证据另存 .local/m23-precommit-20261118-203342/，旧报告保留。没有新增原生 R、实拍、控件或第二台 Windows 验收。


## M6.2 当前实机验收表（2026-11-18）

开发人员：李磊（lilei）。执行者：Codex（命令行与 Computer Use），未记录李磊本人逐项验收。代码基线 f9cd330；本轮未修改业务代码。环境为本机 Windows 11 x64 / CPython 3.14.10，精确依赖及第二台复验流程见 environment.md。证据目录 .local/m62-20261118/，所有 GUI 视频为 synthetic，不是个人手部数据。下表优先于前文历史阶段的“待验收”描述。

| 验收项 | 本机状态 | 实际证据/结论 | 完整验收仍需 |
|---|---|---|---|
| 解释器、依赖唯一性、双 tracker API | DONE | environment.json、python.txt、pip-check.txt；无依赖冲突 | 第二台独立复验 |
| MP4/mp4v、AVI/MJPG、空格路径、绘图 | DONE | environment.json；每种编码写入/解码均 12 帧，640×480、15 FPS；PNG 可读 | 不等于播放器人工播放验收 |
| 摄像头权限与基础读取 | DONE | 摄像头 0 / MSMF 连读 5 帧，640×480，报告 FPS=30；未保存图像 | 业务摄像头交互及真实手部效果 |
| CLI 与现有软件回归 | DONE | 四个入口 --help；87 项 unittest（10.737 秒是测试时长） | 不代替实机交互和实拍 |
| 首次 ROI 确认/取消 | DONE | KCF 原生拖框 Enter；另一次 Esc 取消，0 帧、interrupted/roi_cancelled，无假视频 | 学生本人复验 |
| 两种 task 的诊断显示、R 确认/取消、Q | DONE | Computer Use 实际观察和操作；gui-kcf、gui-csrt 下 run/CSV/video；详见下表 | 控件显示/保持与控制 dt 尚未实现 |
| 重选事件、索引、源时间、重新预热 | DONE | gui-output-check.json；连续索引、i/15 时间；每个 reset/reset_cancelled 后首行 UNKNOWN、feature 空 | 摄像头暂停控制 dt 联调 |
| EOF、失败释放、防覆盖、输出帧一致 | DONE | unittest.txt 的真实 tracker/编解码闭环及故障注入；GUI Q 结果实际解码通过 | EOF 本轮为自动闭环；故障注入不是设备故障实测 |
| 正式 --eval 禁 R、完整控件/overlay | BLOCKED_EXTERNAL | CLI 当前拒绝 --eval；循环保护仅自动测试通过 | widgets/overlay 到位并联调后原生验收 |
| KCF 真手横移、CSRT 真实尺度变化 | BLOCKED_EXTERNAL | 无真实短片；合成纹理的标签及框漂移不证明手部效果 | 真实素材与人工检查 |
| 第二台 Windows 安装/依赖/API/GUI/编码/摄像头 | BLOCKED_EXTERNAL | 未提供第二台解释器与实际执行报告，旧设备不可用信息未被新证据更新 | 依 environment.md 在第二台执行并回传 |

### 本轮原生窗口结果

| 运行 | 初始 ROI | reset 帧/新 ROI | reset_cancelled 帧 | Q 帧 | 预测/解码帧数 |
|---|---|---|---|---|---|
| gui-kcf | (180,141,120,119) | 198 / (199,141,119,119) | 314 | 454 | 455 / 455 |
| gui-csrt | (180,140,120,120) | 253 / (194,141,119,119) | 331 | 442 | 443 / 443 |

两次视频提前 Q 都是 interrupted/quit，不标 completed；首次 ROI 取消另存 gui-first-cancel。CSV 事件顺序均为 reset、reset_cancelled、quit。重选前后的画面实际观察到恢复跟踪；重新预热由保存行验证，不以截图采样速度推断。CSRT 使用 student=lilei 的诊断运行验证共享框架，不是徐文杰个人成果。

输入法问题复现：中文状态会截获 r，切换英文后正常进入重选。一次工具报告检测到窗口用户输入，重新观察确认仍停留选框后再按 Enter；不把该提示视为学生独立完成验收。没有修改输入法系统设置。未发现本轮需要修复的业务代码问题。

实际运行命令（本机配置已点源；输出目录已存在，复验须换新目录）：

```powershell
& $ProjectPython scripts/check_environment.py --codecs --plot --camera 0 --report .local/m62-20261118/environment.json
& $ProjectPython -m unittest discover -s tests -v
& $ProjectPython -c "import sys; from pathlib import Path; sys.path.insert(0,'tests'); from test_pipeline import write_synthetic; write_synthetic(Path('.local/m62-20261118/synthetic gui.avi'),count=3600)"
& $ProjectPython main.py --task kcf --student lilei --video '.local/m62-20261118/synthetic gui.avi' --out .local/m62-20261118/gui-kcf
& $ProjectPython main.py --task csrt --student lilei --video '.local/m62-20261118/synthetic gui.avi' --roi 180 140 120 120 --out .local/m62-20261118/gui-csrt
& $ProjectPython main.py --task kcf --student lilei --video '.local/m62-20261118/synthetic gui.avi' --out .local/m62-20261118/gui-first-cancel
```

M6.2-LOCAL DONE 仅表示本表可验证的诊断范围；M6.2 整体 BLOCKED_EXTERNAL。不得将本次结论写为全产品验收通过。第二台有硬件问题时先保存软件/API/编码结果，摄像头与 GUI 分项保留外部阻塞，不停止其余可运行检查。

## 组件单元验证（2026-11-19）

开发人员：徐文杰（xuwenjie）。验证由 Codex 执行，**未记录本人手工操作验收**。全部素材为 synthetic。

| 模块 | 测试数 | 覆盖 |
|---|---|---|
| `widgets.py` | 31 | 初始值、方向与速度、冻结、边界钳制、dt 处理、配置校验、绘制健壮性 |
| `overlay.py` | 23 | 输入画面不可变、返回新对象、框边界与异常、状态配色、metrics 容错 |
| `plots.py` | 24 | PNG 可解码、原始计数保真、NaN 语义、阈值单值与双值 |
| `record.py` | 22 | 参数校验、采集循环、manifest 表头与 BOM、覆盖保护、零帧清理 |

> 2026-11-24 复核：`1ff97b7` 为 overlay 与 record 补充了测试，当前实际为 `overlay.py` 24 项、`record.py` 25 项；`widgets.py` 31 项与 `plots.py` 24 项不变。上表保留 2026-11-19 首次交付时的数字，不追溯改写。

突变验证：冻结失效、边界钳制移除、方向反转、`frame.copy()` 移除、LOST 配色改绿、矩阵归一化、缺失值填 0、删除阈值排序、去掉覆盖保护、就地污染原帧，均被对应测试捕获。三处未检出（零面积框过滤、`abs()` 阈值兜底、`utf-8-sig` 编码分支）经查为冗余防护，其中后两处已通过简化实现消除冗余。

本阶段**未接入 `main.py`**：控件尚未驱动画面，`control_value` 仍为空列。接入与端到端验证见后续接入 PR。

未覆盖：真实摄像头采集、真实窗口交互、实拍手部素材下的任何效果与指标。

## 控件接入验收（2026-11-19）

开发人员：徐文杰（xuwenjie）。接入属 M2.3 [L] 的协作完善。验证由 Codex 执行，**未记录本人手工操作验收**。

### 端到端结果

`main.py --task kcf --video <40 帧合成平移视频> --roi 20 180 120 120 --no-display`

| 检查项 | 结果 |
|---|---|
| 首帧 `control_value` | 0.5（滑块初始值） |
| 全过程范围 | [0.5, 1.0]，未越界 |
| UNKNOWN 帧 | 控件保持 0.5 不变 |
| 跟随 RIGHT | 末帧升至 1.0 |
| `run.json` | `output_profile=interactive_control`、`control_available=true`、`evaluation_eligible=true`、`pending_components=[]` |

**CSRT 路径的限制**：同一合成序列上全程 STILL、控件保持 45.0。原因是 CSRT 框尺寸始终停在 120×120，未跟随目标缩放；纯色与带纹理两种构造都试过，尺度估计均未收敛。这是素材局限而非接入错误，实拍远近素材下的表现待补。

### R 键与 dt

R 键沿用 M2.3-CORE 的实现，本次仅追加 `reset_pending`，使重选后的第一帧不推进控件。取消与成功两条路径的事件内容、历史重置由 `tests/test_control_integration.py` 断言。

### 带控件的成对重跑

同视频同 ROI 两次独立运行：均 40 帧，比对 11 列（排除运行时 `processing_ms`）差异 0，内容哈希一致。

### 未覆盖

真实窗口下的 R 拖拽、真实摄像头采集、实拍素材下的动作判定与 CSRT 尺度响应、任何正式指标。


## PR #3 修复回归（2026-11-23）

开发人员：李磊（lilei）；Codex 执行。基于 e6c8d70，202 项 unittest 全部通过，6 项新增测试覆盖处理耗时/ALG FPS、零耗时、显示标签、断流保留部分文件且不污染 manifest、错误尺寸、主动退出。原断流测试改为要求抛错；正常录制测试用确定时钟达到时限，不能再依赖摄像头失败作为正常结束。

计时回归注入 50ms 控件耗时与 200ms 绘制耗时：CSV 记录 50ms、显示 ALG FPS=20，源 FPS=15、写出 FPS=15、timestamp=frame_idx/15；首帧计时留空。断流回归使用两帧 synthetic 后返回失败，验证错误、资源释放、原 manifest 字节不变及两帧部分视频可重新解码。零帧/尺寸失败不留下空录像。正常 Q 退出仍记录实际一帧。

默认 API、pip check、mp4v/MP4、MJPG/AVI、绘图与 CLI 帮助通过；证据在修复工作树 .local/pr3-fix-*。以上不代表摄像头/原生 GUI/真实手部或学生本人已验收。

## P0 完整控件、绘图与实拍短片验收（2026-11-24）

开发人员：李磊（lilei）。基线 0de146b 加本轮未提交 evaluate/tests/文档改动；准确提交标识以随后 Git 历史为准。用户配合真实手部录制，Codex 完成选框、原生窗口操作、测试与输出核查；不代表李磊本人独立操作全部验收。未启动多代理。

| 检查 | 实际证据与结论 |
|---|---|
| 全量回归 | 205 项 unittest 通过；.local/p0-20261124/unittest-precommit.txt |
| 单次评估图表 | 两任务 synthetic fixture 输出 summary、3×5 confusion 和 feature_curve；原计数/源时间/缺失特征/任务阈值一致，PNG 解码与可视检查通过；失败/已存在文件不留下新 summary |
| KCF 原生窗口 | 首次拖框确认、R 取消、R 新框确认、Q 实际操作；339 行/339 解码帧；reset_cancelled→reset→quit |
| CSRT 原生窗口 | 同上，圆形控件实际可见；303 行/303 解码帧；reset_cancelled→reset→quit |
| 首次取消 | Esc 返回空 ROI；0 帧、interrupted/roi_cancelled |
| 两任务 --eval | 实际按 R 未进入重选；各 240 行/240 解码帧，自然 EOF completed，events 仅表头 |
| 控件冻结与历史 | GUI 保存结果中 reset 后首帧 UNKNOWN 且值不变；所有 STILL/UNKNOWN 帧冻结；连续索引与 frame_idx/fps 一致。LOST 由自动测试覆盖，本轮未宣称原生窗口触发 LOST |
| HIK 录制 | dshow 索引 1；横移 597 帧/20.004 秒/29.844 FPS；远近 600 帧/20.026 秒/29.961 FPS；两片实际可解码，原片哈希未变 |
| 准备阶段清洗 | 两片均从 2.0 秒开始，保留至 EOF；537/540 帧。计划与实际日志独立，理由是初始手未完整入镜，与算法结果无关 |
| 横移复验 | 首次 ROI (425,175,180,275) 在脸部背景漂移；保留原结果。掌部 ROI (440,300,100,120) 同片复验，537 帧完整；抽查 90/240/390/530 帧框位于掌部，LEFT/RIGHT/STILL 均出现，滑块范围 [0,1] |
| 远近复验 | 首次 ROI (195,125,290,350) 含较多背景；保留原结果。掌部 ROI (215,280,145,170) 复验，540 帧完整；同组抽查可见掌部跟随及尺度变化，框面积范围 9936～63609 像素平方，圆半径 [20,90] |

真实运行输出位置：results/lilei/p0-lateral-20261124、p0-depth-20261124 为初次大框；p0-lateral-palm-20261124、p0-depth-palm-20261124 为掌部复验。原片位于 data/lilei/raw/LL_validation_*_20261124_01.avi；清洗计划 cleaning_plan_validation_20261124.csv 与 cleaning_log.csv 保留。以上目录不提交远端。原命令将背景记为 simple，画面核对后 manifest 更正为 clutter 并追加原因，保留两次选框运行。

边界：两段只用于工程验证，存在准备动作、部分手指接近/超出画面及背景干扰，不能直接作为完整正式课程数据。统计的状态次数、控件/框面积范围只是程序观测，不是准确率或真实距离。没有人工逐帧标签、IoU 真值或正式 summary；CSRT 运行 student=lilei，仅是共享框架测试。保留失败案例，不用 tracker_ok=true 代替正确定位。M1.2/M2.4 基础短片验证完成；长时/挑战场景效果、第二台 Windows 和完整个人实验仍待完成。

证据：.local/p0-20261124/gui-checks.json、real-observations.json、real-palm-checks.json、raw-sha256.json、record-*.txt、environment.json 与抽查图像。自动校验为全部帧完整性/冻结/边界，视觉判断仅覆盖所述抽查帧。
