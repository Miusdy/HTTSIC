# 功能与实机验收记录

日期：2026-11-16（Asia/Shanghai）。开发人员：李磊（lilei）。验证由 Codex 执行，未记录学生本人验收。以下保留 M1 最小跟踪闭环证据，M2.1 动作核心与配置验收见文末；所有素材及数值样例均为 synthetic，没有使用真实手部视频或生成课程实验结果。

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
