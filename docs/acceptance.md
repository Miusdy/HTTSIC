# 功能与实机验收记录

日期：2026-11-16（Asia/Shanghai）。开发人员：李磊（lilei）。本轮由 Codex 执行，未记录学生本人验收。范围为 M1 最小跟踪闭环；所有素材均为 synthetic，没有使用真实手部视频或生成课程实验结果。

## 实现与输出边界

- main.py 为入口；tracking.py 管 KCF/CSRT 创建、ROI 校验和初始化；video_io.py 管输入、时间戳、缩放、writer 和解码核验。
- 视频时间为 frame_idx/fps；有效元数据 FPS 优先，缺失时才用 --fps。摄像头在 read 后立即取单调时钟，以首帧为零；报告 FPS 仅用于播放，缺失时使用 30 FPS 播放默认值，无自动后端重试。
- 宽度取配置偶数值，按比例计算整数高度；高度为奇数时在底部复制一行满足编码尺寸，不将图像拉伸到任意高宽。ROI 使用实际输出坐标，mirror=true 拒绝。
- 画面只绘制 M1 框与诊断文字 INIT/TRACKING/LOST；复制后绘制，原帧交给 tracker。TRACKING 只表示 API 成功且框有效，不表示定位正确；没有 LEFT/RIGHT 等动作标签。
- raw_boxes.csv 为 UTF-8 BOM，包含 frame_idx、timestamp_s、tracker_ok、bbox_valid、x/y/w/h、area；首帧 tracker_ok 留空，失败观测的框与面积留空。bbox_valid 独立记录框几何有效性，不能用它代替 tracker_ok。
- tracked.mp4（配置 MJPG/.avi 时为 tracked.avi）一处理帧写一帧，正常 EOF/Q 后关闭再逐帧读回核对数量、尺寸和 FPS。m1_run.json 记录参数、ROI、计数和结束状态；视频 Q 为 interrupted/quit，首次取消为 interrupted/roi_cancelled，输入/writer 等失败为 failed，键盘中断为 interrupted。
- 以上是 M1 诊断输出，不能交给正式 evaluate。M2 的 MotionJudge、控件和 R 重选、M3 的完整 run.json/predictions.csv/events.csv 仍待实现；当前 --eval 明确报错。没有接管 X 的 overlay/widgets/plots。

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
| M2 R、动作与控件集成 | TODO | 后续实现，X 的 widgets/overlay 待交接 |

已有摄像头时可从项目根目录启动（会保存诊断视频，输出目录必须新建或为空）：

```powershell
. .\.local\use-environment.ps1
& $ProjectPython main.py --task kcf --student lilei --camera 0 --out results/lilei/m1_camera_01
```

首帧拖拽 ROI 后 Enter，Esc 可取消；跟踪时切英文后按 Q 退出。该命令是待现场验收入口，本轮未将其记为已执行。获得真实短片后，用 --video 替代 --camera；自动回放再加 --no-display 和实际 ROI 四个整数。raw_boxes.csv 的横向中心 `(x+w/2)` 与面积 `w*h` 可供 M1.2 检查原始框曲线，面积不代表厘米距离。

已知 I/O 限制：OpenCV read=false 在没有可信帧数元数据时不能可靠区分解码失败与 EOF；当前有总帧数时拒绝提前结束，缺失时按后端结束信号收尾。因此 M1 诊断输出不作正式完整性证明，M3/M5 还需按正式帧契约验收。
