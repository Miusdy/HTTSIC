# HTTSIC — Coding Agent 开发路线图

> 仓库：https://github.com/Miusdy/HTTSIC  
> 版本：1.0 / 2026-11-13  
> 目标平台：Windows 原生桌面环境  
> 执行对象：负责完整实现的 coding agent；人工负责人：李磊、徐文杰  
> 初始状态：编写本文时 GitHub Contents API 返回仓库为空；后续执行前必须重新检查实际文件。  
> 本文件建议放在仓库根目录 `roadmap.md`。所有项目路径均相对仓库根目录。

## 0. 给 Coding Agent 的执行指令

### 0.1 执行范围

按本文从空仓库实现一个可在 Windows 上运行的 Python 手部跟踪与交互程序。本文已包含实现必需的约定，不依赖先前聊天。原开发文档中与本文冲突的 Windows 环境、文件结构、分工、接口与评估口径，以本文为准。

必须按里程碑顺序开发，并在每个里程碑结束时更新 `docs/progress.md`。先交付可运行的最小闭环，再增加辅助工具。不得一次性生成大量只有占位符的文件并声称功能完成。

实际执行前读取仓库已有的 AGENTS.md、roadmap.md、docs/progress.md 和相关代码。保留已有有效实现与用户修改。本文中的负责人是模块责任归属，不是让 agent 伪造个人提交身份；单个 agent 可顺序完成全部模块，无须自动启动多代理。

### 0.2 状态与证据

每个任务只使用以下状态：`TODO`、`IN_PROGRESS`、`DONE`、`BLOCKED_EXTERNAL`。

- DONE：实现完成，且本任务要求的验证已执行，有命令或人工证据。
- BLOCKED_EXTERNAL：确实缺少 Windows 桌面、摄像头、个人实拍数据或人工真值；记录所缺输入，继续其他不依赖它的任务。
- 编写代码、通过合成数据测试、通过 Windows 实拍验证是三件事，分别记录。
- 禁止伪造视频、人工标注、测试日志、实验指标、学生贡献或 Windows 验证结论。
- 合成样例只能用于软件验证，必须标识 synthetic，不能作为课程实拍数据。

### 0.3 工程复杂度限制

必须：Python＋OpenCV contrib＋NumPy；结果图用 matplotlib；标准库完成 CLI、JSON、CSV、测试和路径处理。

不实现：网页、数据库、账户系统、深度学习训练、GPU 部署、多目标跟踪、系统鼠标键盘控制、复杂 GUI、插件机制、全版本兼容层、自动重连、全局重试和大面积异常吞噬。不引入 Docker、WSL、Linux shell 或 macOS 工具作为开发依赖。

第一版不引入 MediaPipe。它仅为核心项目完成后的候选扩展，不能替换 KCF/CSRT，不能成为完成本 roadmap 的前置条件。

## 1. 产品目标与课题对应

| 课题归属 | 算法 | 输出状态 | 交互演示 |
|---|---|---|---|
| 李磊 | KCF＋横向位移 | LEFT / RIGHT / STILL | 虚拟滑块左右移动 |
| 徐文杰 | CSRT＋框面积变化 | APPROACH / AWAY / STILL | 虚拟圆放大、缩小 |

两种任务另有 UNKNOWN（历史不足）与 LOST（当前跟踪无效）。这些状态冻结控件。

输入支持一个摄像头或一个视频文件；首帧手动框选单只手；运行时显示框、状态、性能和控件；输出逐帧 CSV、带标注视频、配置快照与实验指标。

面积变化仅表示靠近/远离趋势，不是厘米距离；跟踪器返回成功不代表框一定跟对。方向按画面坐标定义，默认不镜像。

两人可以共享代码，但分别采集、清洗、标注与评估自己的数据。李磊承担主要代码框架，包括 CSRT 接入及远近判断核心；徐文杰负责配套组件，并负责理解和验证本人 CSRT 课题。代码责任与个人实验责任分开记录。

## 2. Windows 开发环境

### 2.1 目标配置

| 项目 | 约定 |
|---|---|
| 系统 | Windows 11 x64 为主验收环境；有条件可验证 Windows 10 x64，不能未经验证宣称支持 |
| 终端 | Windows PowerShell 5.1 或 PowerShell 7，所有说明给 PowerShell 命令 |
| Python | 优先已有 Miniconda/Anaconda base，推荐 Python 3.11 x64；已有可兼容的 3.10～3.12 可先验证，不强制改 base 版本 |
| 环境管理 | 不主动新建 venv、virtualenv 或 conda 环境；所有 pip 调用使用指定解释器的 `-m pip` |
| IDE | VS Code 或 PyCharm，解释器必须与命令行一致 |
| Git | Git for Windows；不依赖 Git Bash |
| 摄像头 | 内置或 USB 摄像头，建议可输出 640×480；摄像头权限允许桌面应用访问 |
| 硬件 | 普通笔记本 CPU、建议 8GB 内存、至少 2GB 可用空间；无独显要求 |
| 包 | opencv-contrib-python 4.x 桌面版、NumPy、matplotlib；不装 headless |

Python 包版本由 M0 在 Windows 上验证后精确锁定。推荐版本是环境选择建议，不是已经验证过的兼容矩阵。若 base 与依赖冲突，报告具体冲突，不擅自升级整套 base 或删除其他项目依赖。

### 2.2 初始化命令模板

以下在 Windows PowerShell 执行；`$ProjectPython` 是任务变量，不覆盖 HOME 等系统变量。若当前已在仓库中，跳过 clone；空仓库 clone 警告是正常现象。

```powershell
git clone https://github.com/Miusdy/HTTSIC.git
Set-Location .\HTTSIC

# Conda 已对当前终端可用时：
conda activate base
$ProjectPython = (Get-Command python).Source
& $ProjectPython -c "import sys, platform; print(sys.executable); print(sys.version); print(platform.platform()); print(platform.architecture())"
& $ProjectPython -m pip show opencv-python opencv-contrib-python opencv-python-headless opencv-contrib-python-headless numpy matplotlib
```

确认输出确实为 base 解释器；若 conda 未初始化，直接把 `$ProjectPython` 设为该机器已有 base 的 `python.exe` 完整路径。不得把其他机器用户名或 macOS 路径写进代码。

首次没有 OpenCV 时：

```powershell
& $ProjectPython -m pip install "opencv-contrib-python>=4.8,<5" numpy matplotlib
& $ProjectPython -c "import cv2; print(cv2.__version__); print(cv2.TrackerKCF_create()); print(cv2.TrackerCSRT_create())"
```

同一环境只能有一种提供 cv2 的 OpenCV 分发包。存在冲突时先明确来源再处理，禁止把普通版、contrib 版、headless 版叠加安装。Windows DLL 导入失败可按官方安装说明检查 Visual C++ 运行库；不要求安装完整 Visual Studio 或源码编译 OpenCV。[参考 1]

锁定流程：M0 验证窗口、ROI、跟踪器、视频写入后，将实际版本写入 requirements.txt，形式为 `opencv-contrib-python==实际版本`，NumPy 和 matplotlib 同样处理。不要把整个 base 的 pip freeze 填入项目依赖。第二台 Windows 机器执行 `& $ProjectPython -m pip install -r requirements.txt` 并复验；记录准确 Python 版本。

### 2.3 Windows 特定约定

- 仓库路径可含空格；代码使用 pathlib，命令参数包含空格时加双引号。
- 文本统一 UTF-8；CSV 写 `encoding="utf-8-sig", newline=""`，读用 utf-8-sig，方便 Windows Excel 查看。
- GUI 在原生桌面运行，不通过远程无界面进程假装验证 selectROI/imshow。
- 摄像头默认 OpenCV 自动后端；提供 `--camera-backend auto|dshow|msmf` 手动选择，不自动循环重试多个后端。
- 视频写出默认 mp4v/MP4，写出后必须重新打开检查。若机器不支持，允许配置 MJPG/AVI，记录实际编码与文件名；不静默生成空视频。
- 基础版不依赖 FFmpeg 命令行；摄像头原始采集保存 MJPG/AVI，清洗保持原 FPS。可变帧率手机素材不纳入首版标准数据集。

## 3. 项目结构与个人责任

标记：`[L] 李磊`、`[X] 徐文杰`、`[P] 各自独立`。同一文件有且只有一个主负责人，agent 在该归属下实现；责任人负责阅读、解释及验收。

```text
HTTSIC/
├── roadmap.md                        [L] 本执行规范
├── README.md                         [X] Windows 使用说明，L 审核命令
├── requirements.txt                  [L] Windows 验证后的精确依赖
├── .gitignore                        [L] 排除视频、结果、缓存、个人环境
├── main.py                           [L] 唯一跟踪入口：CLI、生命周期、主循环
├── tracking.py                       [L] KCF/CSRT 创建与 ROI 初始化
├── motion.py                         [L] 两类特征、时间窗口、EMA、状态确认
├── video_io.py                       [L] 输入读取、时间戳、缩放、结果 writer
├── result_io.py                      [L] run.json、CSV、完成状态与事件
├── prepare_data.py                   [L] 按清洗计划处理个人数据
├── evaluate.py                       [L] 真值对齐、指标、批次汇总
├── widgets.py                        [X] 滑块/圆的状态与绘制
├── overlay.py                        [X] 框、文字、性能叠加
├── plots.py                          [X] 曲线、混淆矩阵
├── record.py                         [X] 独立摄像头原始数据采集小工具
├── config/
│   ├── kcf.json                      [L] 左右任务配置
│   └── csrt.json                     [L] 远近任务配置
├── scripts/
│   └── check_environment.py           [X] 版本、API、编码、可选 GUI/摄像头探测
├── tests/
│   ├── test_motion.py                [L] 方向、尺度、窗口重置
│   ├── test_evaluate.py              [L] 分母、丢失、IoU、帧完整性
│   ├── test_pipeline.py              [L] 合成视频闭环、结果帧数
│   └── test_widgets.py               [X] 控件移动、限制和冻结
├── docs/
│   ├── progress.md                   [L] 里程碑状态、证据和外部依赖
│   ├── environment.md                [L] 两台 Windows 环境验证记录
│   ├── data_collection.md            [X] 采集、标注、清洗操作指南
│   ├── acceptance.md                 [L] 功能与实机验收记录
│   ├── contributions.md              [L] 模块归属与真实 AI 辅助记录
│   └── templates/                    [X] 下述 CSV 表头及个人报告模板
│       ├── manifest.csv
│       ├── cleaning_plan.csv
│       ├── labels.csv
│       ├── bbox_gt.csv
│       └── report_template.md
├── data/                             实验素材不进 Git
│   ├── README.md                     [X] 目录与导入说明，可入 Git
│   ├── lilei/                        [P:李磊] raw/ clean/ annotations/
│   │   └── manifest.csv, cleaning_plan.csv, cleaning_log.csv
│   └── xuwenjie/                     [P:徐文杰] raw/ clean/ annotations/
│       └── manifest.csv, cleaning_plan.csv, cleaning_log.csv
├── results/<student>/<run_id>/       [P] 程序生成，不进 Git
└── deliverables/                     [P] 提交包，不进 Git
```

不再增加抽象目录层级，保持模块可直接从仓库根目录导入。允许增加短小辅助函数，新增模块需解释它解决的具体复杂度。无需开发安装包、可执行 exe 或 setup.py。

### 3.1 模块边界

- 李磊：整体方案、环境与配置、全部跟踪与判断核心、数据处理、指标和集成验收。预计承担约 70% 框架代码工作。
- 徐文杰：基于固定接口完成显示组件、图表、录制小工具、环境探测及指南模板。预计约 30% 配套代码工作。
- 两人各自：本人 12 段原始视频、清洗理由、人工真值、调参、正式实验、个人报告与答辩。
- widgets/overlay/plots 不读取摄像头、不创建 tracker、不决定动作标签、不自行读全局配置。
- record.py 可复用 video_io 的摄像头打开函数，但不能调用跟踪主循环污染原始视频。
- evaluate.py 负责数值计算，plots.py 只接收已算好的数组绘图。

## 4. 固定接口与数据契约

### 4.1 最小公共接口

```python
# tracking.py
def create_tracker(task: str): ...  # task: kcf | csrt

# motion.py：一个普通类即可，不设计继承体系
class MotionJudge:
    def __init__(self, task: str, config: dict): ...
    def reset(self) -> None: ...
    def update(self, bbox: tuple, timestamp_s: float, frame_width: int) -> dict: ...
    # 返回 {"state": str, "feature": float | None, "ready": bool}

# widgets.py
def initial_control(task: str) -> float: ...
def update_control(task: str, state: str, dt_s: float,
                   value: float, config: dict) -> float: ...
def draw_control(canvas, task: str, value: float) -> None: ...

# overlay.py：返回新画面；内部复制，不能修改算法输入
def draw_overlay(frame, bbox, state: str, metrics: dict): ...

# plots.py：不得修改输入指标或重新计算分母
def save_confusion(matrix, true_labels, pred_labels, output_path) -> None: ...
def save_feature_curve(timestamps, features, threshold, output_path) -> None: ...
```

draw_control 在 draw_overlay 返回的副本上绘制。原 frame 始终保留未绘制版本供 tracker 使用。bbox 统一 `(x,y,w,h)`，对应缩放后的非镜像画面。

### 4.2 CLI 契约

跟踪入口 main.py：

| 参数 | 规则 |
|---|---|
| --task | 必填 kcf/csrt |
| --student | 必填 lilei/xuwenjie，用于结果归属；正式实验检查 lilei→kcf、xuwenjie→csrt |
| --camera / --video | 互斥且必须选一个 |
| --config | 可省略，按 task 选 config 下对应文件 |
| --out | 必填；新目录或空目录，拒绝覆盖已有结果 |
| --roi | 四个整数 `x y w h`；省略则 selectROI |
| --eval | 仅视频；禁用 R；异常中止的运行不能用于正式指标 |
| --no-display | 不创建窗口；要求视频＋显式 ROI；用于自动测试与批量重跑 |
| --fps | 视频元数据 FPS 无效时提供；有效时不覆盖；不是加速/减速选项 |
| --camera-backend | auto/dshow/msmf，默认 auto，仅摄像头适用 |

快捷键 Q 正常退出，R 在非评估的显示模式重新框选当前帧。取消首次 ROI 正常结束；取消 R 的 ROI 保留旧 tracker 与控件值，但重置动作历史和控制 dt，等待预热。重新选框成功则重建 tracker、重置历史、保留控件值并记录事件。

每个 CLI 都提供 --help。未知 task、错误参数组合直接 argparse 报错，无需容错猜测。

### 4.3 默认配置

下例为 KCF 配置。CSRT 的生效面积比阈值见 config/csrt.json，当前为 0.05。

```json
{
  "resize_width": 640,
  "mirror": false,
  "window_s": 0.3,
  "ema_alpha": 0.4,
  "confirm_s": 0.1,
  "eval_warmup_s": 0.4,
  "dx_threshold": 0.02,
  "area_ratio_threshold": 0.08,
  "slider_speed": 0.4,
  "radius_speed": 35.0,
  "video_codec": "mp4v",
  "video_extension": ".mp4"
}
```

首版 mirror 只支持 false，若改为 true 明确报不支持，避免标注坐标不一致。宽高等比例缩放，保证编码所需的偶数宽高，ROI 和真值使用实际输出尺寸。不要拉伸图像。

基线配置由改进配置复制后只改 `ema_alpha=1.0`、`confirm_s=0.0`；两者 `eval_warmup_s` 一律 0.4，保证评分帧集合相同。正式调参若扩大时间窗口，成对更新并冻结共同预热值，使其至少覆盖两版本所需的初始化时间。

### 4.4 动作与时序规则

1. 视频时间 `frame_idx / fps`，索引从 0 开始；摄像头每次读到图像立即用单调时钟取相对时间。不得把算法处理时间当动作时间。
2. init 首帧调用 judge.update 用于播种历史，但输出 UNKNOWN。OpenCV init 返回 None，不能当布尔失败判断；update 返回 ok、bbox。[参考 2]
3. 对归一化中心 `u=(x+w/2)/frame_width`（KCF）或面积 `A=w*h`（CSRT）做 EMA，首次直接取原值。
4. 历史参考为不晚于 `t-window_s` 的最近样本。保留覆盖窗口所需的最少 deque 样本及一个边界前样本；找不到参考则 UNKNOWN。
5. KCF 特征为平滑 u 的窗口差，超过 ±0.02 分别 RIGHT/LEFT，其他 STILL。
6. CSRT 特征为 `A_smooth(t)/A_smooth(t_ref)-1`，高于正阈值或低于负阈值分别输出 APPROACH/AWAY，其他 STILL。必须滑动参考，不能一直对首帧。
7. 候选标签持续 confirm_s 才更新确认状态；候选改变重新计时；ready 首次变 true 时确认状态初始 STILL。confirm_s=0 时本帧立即采用候选。
8. tracker ok=false 或边框尺寸非正：LOST、框与特征留空、reset judge、控件冻结；后续跟踪成功也需重新预热。记录 API 失败与框无效的区别。
9. 滑块值初始 0.5，范围 [0,1]，左右按 ±slider_speed×dt 更新；圆半径初始 45，范围 [20,90]，远近按 ±radius_speed×dt 更新。STILL/UNKNOWN/LOST 不变。
10. ROI 选择期间不计入控件 dt；重置后第一帧 dt=0，源视频时间戳仍连续，不重编号。

### 4.5 输出文件及字段

每次运行结果目录：

```text
run.json             # 配置、输入、版本、初始 ROI、状态
predictions.csv      # 所有源帧，一帧一行，含初始化与失败
events.csv           # 重选框、取消、退出事件，零事件也保留表头
annotated.mp4        # 或显式配置 annotated.avi
summary.json         # evaluate 生成
confusion.png        # evaluate 调用 plots 生成
feature_curve.png    # evaluate 调用 plots 生成
```

run.json 至少：schema_version=1、student、task、input_path/camera_index、clean_id（视频文件名主干）、配置快照、初始 ROI、实际输出尺寸、source_fps、写出 FPS/codec、Python/OpenCV/NumPy 版本、Windows 版本、CPU 描述、开始时间、processed_frames、status、stop_reason、代码 commit（获取不到写 null）。status 为 running/completed/interrupted/failed。视频仅自然 EOF 为 completed；摄像头 Q 可标 completed。选框取消单独写 stop_reason=roi_cancelled，不产生假完整实验。

predictions.csv：

```text
frame_idx,timestamp_s,tracker_ok,bbox_valid,x,y,w,h,feature,state,control_value,processing_ms
```

首帧 tracker_ok 留空（未调用 update），bbox_valid=1，state=UNKNOWN，processing_ms 留空；其余 tracker_ok 为实际返回的 0/1，bbox_valid 独立记录。无效框及特征留空，不用 0 伪造观测。JSON 无法计算的指标用 null，禁止 NaN。

events.csv：`frame_idx,timestamp_s,event,roi_x,roi_y,roi_w,roi_h`。事件名限定 reset、reset_cancelled、quit；同一帧可多个事件。

所有成功读入并处理的帧均写 CSV 和视频，数量一致。离线逐帧不跳帧，writer 使用源 FPS，waitKey 延迟不能决定算法时间。摄像头写出 FPS 仅为播放速率，真实动作时间以 CSV 为准。

## 5. 数据与实验工具

### 5.1 个人数据计划

每人独立 12 段，每段 20～30 秒，固定机位，初始约 2 秒静止；包含三类动作。简单背景 6 段（3 调参/3 测试）、复杂背景 3 段（1/2）、挑战场景 3 段（1/2）。合计每人 5 调参、7 测试。

按完整原始视频划分，同一原始录制的裁剪片段不得横跨调参/测试。两人不能共用原始素材；相同场景可以重新独立拍摄。远近任务固定手型和朝向，缓慢移动。

### 5.2 采集工具（X）

```powershell
& $ProjectPython record.py --student lilei --camera 0 --raw-id LL_simple_01 --condition simple --split tune --seconds 25
```

参数 student、raw-id、condition、split 必填；condition 为 simple/clutter/challenge，split 为 tune/test。默认保存 `data/<student>/raw/<raw_id>.avi`，MJPG，640×480，请求 30 FPS，禁止覆盖同名文件；记录真实帧数、墙钟采集时长和实测采集率，追加 manifest。预览允许提示文字，但 writer 必须写未叠加原帧。Q 结束后仍记录实际时长。

原始 AVI 为固定播放 FPS，若实测采集率与写出 FPS 差异大，标注为时间失真并重新录制；不能把这类视频的媒体秒数当精确物理时间。正式动作识别可用帧标注，不把其延迟解释为真实摄像头响应。

manifest.csv：`raw_id,owner,path,captured_at,device,width,height,fps,frame_count,duration_s,capture_elapsed_s,measured_capture_fps,condition,split,notes`。所有路径相对仓库根目录。

### 5.3 清洗管线（L）

将人工“计划”与程序“实际日志”分开，避免读取输出日志当作输入：

- cleaning_plan.csv：`raw_id,clean_id,start_s,end_s,operation,reason`。
- operation：trim_resize、copy、exclude；区间左闭右开，copy 可留时间为空。
- cleaning_log.csv：`raw_id,clean_id,operator,start_s,end_s,operation,reason,input_fps,output_fps,output_width,output_height,output_frames,output_path,status`。

```powershell
& $ProjectPython prepare_data.py --student lilei --plan data/lilei/cleaning_plan.csv
```

依据 manifest 找 raw，输出 clean/<clean_id>.mp4。trim_resize 用 `start_s <= frame_idx/fps < end_s`，保持输入 FPS、宽 640、等比例缩放。copy 原样复制，不谎报已缩放；后续运行时仍统一变换。exclude 只记日志不删原片。原始数据永远只读。

每个 clean_id 唯一；已存在输出拒绝覆盖。日志使用实际读取与输出值，不能直接照抄预计帧数。清洗理由只允许与素材质量、准备或结束阶段相关，不因算法效果差删掉挑战样本。

### 5.4 人工标注和评估（L 核心，X 模板与出图）

labels.csv：`clean_id,start_frame,end_frame,label`。基于清洗后视频的帧号，0 起始、左闭右开、无空洞/重叠、覆盖全片。标签为本任务三个动作或 UNSCORABLE。仅完全不可判定区间使用 UNSCORABLE，不能把算法失败改成不可评分。

bbox_gt.csv：`clean_id,frame_idx,x,y,w,h,visible`。约每秒抽一帧，坐标在 main.py 实际缩放后的画面上标注；若 clean 视频未缩放，按相同变换显示后再标。visible=0 的坐标留空。

首版无需实现专业标注 GUI。指南给出用视频播放器查看帧、表格填写区间，以及 OpenCV selectROI 标少量抽查框的方法；agent 可以在现有工具中增加简单标注子命令，但不能膨胀成独立产品。

```powershell
& $ProjectPython evaluate.py --run results/lilei/test01 --labels data/lilei/annotations/LL_simple_01_c01_labels.csv --bbox-gt data/lilei/annotations/LL_simple_01_c01_bbox_gt.csv
```

正式评估先检查：run.status=completed；视频帧索引连续完整；labels 覆盖且 clean_id 匹配；无 reset；预测与视频总帧数一致。缺帧不得通过内连接静默丢弃，直接报错。测试用合成 fixture 可调用内部纯计算函数，不冒充正式 run。

评分固定如下：

- 评分集合：排除 t<eval_warmup_s 和 UNSCORABLE；后续 LOST/UNKNOWN 均算错误。
- 准确率：正确帧数/评分帧数；每类召回：该类正确数/该类真值数；缺失类别用 null，并报告实际参与宏平均的类别数。
- 混淆矩阵：3 个真值行、5 个预测列（三类动作＋UNKNOWN＋LOST），不能丢掉失败列。
- API 失败率：tracker_ok=0 数量/非空 tracker_ok 数量；另报 bbox_valid=0 比例。均不命名为跟踪准确率。
- 抽查 IoU：visible=1 的抽查帧，失败预测记 0；IoU≥0.5 比例和平均 IoU；visible=0 单独统计。
- 算法 FPS：1000/平均 processing_ms。计时只覆盖 update、judge、control，排除 I/O、绘制与等待，首帧不参与。
- 延迟：人工选取若干动作段，记录动作开始到首次正确确认时间及未识别段数，可在报告中统计，不要求额外实时性能系统。
- 全部指标输出分子/分母，UNSCORABLE 占比、预热排除数、实际评分数。分母为 0 输出 null。

每人 7 个测试视频分别跑 baseline/improved，同一视频复用相同首帧 ROI。结果按视频、场景、总体汇总；总体准确率使用计数汇总，不把视频均值当总体准确率。提供 `evaluate.py --aggregate <包含各运行目录的批次目录>` 读取 summary.json；按 student/task/variant 分组，禁止混合基线和改进结果。

为支持批次分组，main.py 增加 `--variant baseline|improved`（默认 improved），写入 run.json；baseline 在加载配置后覆盖 alpha 与 confirm_s，并把最终生效配置完整保存。场景和 split 从对应个人 manifest/cleaning_log 关联，找不到时保留 null 并报告，不能根据文件名猜测。

## 6. 按依赖顺序实施

依赖链：`M0 → M1 → M2 → M3 → M4 → M5 → M6`。M2 固定组件接口后，X 组件可独立实现，但集成必须由 L 主流程统一调用。下列天数是建议，不是必须等待的日期。

### M0 — 仓库与 Windows 环境（第 1 天）

- [ ] M0.1 [L] 检查仓库和现有指令；建立 .gitignore、进度文件和基础配置。
- [ ] M0.2 [X] 实现 check_environment.py：默认只检查版本与 API；--gui 显示并手动关窗；--camera 0 测摄像头；编码检查写临时视频后读回，清理临时产物。
- [ ] M0.3 [L] 在 Windows 验证两个跟踪器、ROI、摄像头和视频编码，锁定依赖，记录环境。

完成条件：Windows 验证有证据；两种 tracker 可创建；两人解释器信息明确。没有 Windows 时 M0.3 保持 BLOCKED_EXTERNAL，允许继续与平台无关的实现，不宣称原生测试通过。

### M1 — 最小跟踪闭环（第 1～2 天）

- [ ] M1.1 [L] 实现 CLI、video_io、tracking，首帧手动/显式 ROI，逐帧 update、框显示、Q 退出和释放。
- [ ] M1.2 [L] 两种 task 各跑一段短视频，确认 KCF 跟随横移、CSRT 框面积随远近变化；记录原始框曲线。
- [ ] M1.3 [L] 提供 --no-display 路径，以合成素材验证读写闭环，标注 synthetic。

完成条件：真实短样片可初始化、跟踪、退出；CSRT 尺度曲线可观察。若缺实拍样片，只完成软件闭环，实拍项记录外部依赖；不能用合成素材证明手部算法有效。

### M2 — 动作核心与小组件（第 3～4 天）

- [ ] M2.1 [L] 完成 MotionJudge 两种任务、窗口、EMA、确认、reset 及配置加载。
- [ ] M2.2 [X] 完成 widgets、overlay；无效状态冻结、边界限制、英文状态文字。
- [ ] M2.3 [L] 接入组件，完成 R、取消、重新预热、--eval 禁用 R。
- [ ] M2.4 [L/X] 运行 motion/widget 测试和两种任务短视频回归。

完成条件：两种任务均能驱动控件；增加后停止的面积序列最终回到 STILL；失败后无旧方向残留；绘制不污染输入。

### M3 — 输出可复现结果（第 4～5 天）

- [ ] M3.1 [L] 实现 result_io，逐帧 CSV、run 元信息、events、视频写入。
- [ ] M3.2 [L] 保存真实状态、异常/提前退出标记、初始 ROI、生效配置与版本。
- [ ] M3.3 [L] 同一视频同一 ROI 重跑，检查数量、索引、坐标与时间戳，禁止覆盖结果。

完成条件：每帧输出齐全；视频可重新打开；失败行留空字段正确；EOF/提前退出可区分；正式评估可辨别不完整运行。

### M4 — 数据采集与清洗（第 5～7 天）

- [ ] M4.1 [X] 实现 record.py、模板与数据采集指南。
- [ ] M4.2 [L] 实现 prepare_data.py，计划与实际日志分离，保持原数据只读。
- [ ] M4.3 [P] 两人各采 12 段、完成清洗、划分与动作真值、抽查框。

完成条件：工具用短素材验证；个人数据具有完整 raw→clean→annotation 对应关系。没有真实数据时 M4.3 保持待办，不阻塞评估函数与模板开发。

### M5 — 评估、出图与实验（第 8～10 天）

- [ ] M5.1 [L] 完成评估校验、准确率/召回/失败率/IoU/FPS、批次汇总及手工 fixture 测试。
- [ ] M5.2 [X] 完成 plots，显示阈值与含失败列的混淆矩阵，图中标注实际任务和单位。
- [ ] M5.3 [P] 只在调参集调整，冻结后对本人测试集运行 baseline/improved。
- [ ] M5.4 [L] 核对评分集合一致、总体计数正确、没有调参测试泄漏。

完成条件：每人 14 次正式运行（7 视频×2 版本）有完整记录；统计可复算。指标不达目标如实记录，不能删除困难样本或编造提升。

### M6 — Windows 验收与交付（第 11～14 天）

- [ ] M6.1 [X] 完成 README、采集指南、报告模板，逐条执行 README 命令检查。
- [ ] M6.2 [L] 完成实机验收表与第二台 Windows 依赖复验，修复影响必做功能的问题。
- [ ] M6.3 [P] 各写个人报告、录制演示、整理本人数据与结果包。
- [ ] M6.4 [L] 完成贡献说明、版本标识、交付索引，逐项检查本节完成条件。

完成条件：源代码交付和个人课程提交分别达到第 8 节标准；如果仍缺实拍或 Windows 验证，报告“软件已实现，课程实验待完成”，不得笼统标记全部完成。

## 7. 验证命令与必要测试

以下从 Windows 仓库根目录运行，前提是按第 2 节设好 `$ProjectPython`。路径中的实验文件需使用真实存在的文件，示例名称不是已提供数据。

```powershell
& $ProjectPython scripts/check_environment.py
& $ProjectPython -m unittest discover -s tests -v
& $ProjectPython main.py --task kcf --student lilei --camera 0 --out results/lilei/demo01
& $ProjectPython main.py --task csrt --student xuwenjie --camera 0 --out results/xuwenjie/demo01
& $ProjectPython main.py --task kcf --student lilei --video data/lilei/clean/LL_simple_01_c01.mp4 --variant improved --out results/lilei/test_improved01 --eval
```

离线重复运行使用首次 run.json 中的真实 ROI，例如命令格式为 `--roi <x> <y> <w> <h>`，四项替换为整数；不预设一个可能不适合视频的框。

最低测试集合：

| 测试 | 必须证明 |
|---|---|
| 横移序列 | 正/负/零位移产生对应状态；小于阈值保持静止 |
| 面积序列 | 增/减/固定判断正确，增大后停住能回 STILL |
| 时间窗口 | 不足窗口 UNKNOWN，reset 后不复用旧参考 |
| 连续确认 | 短抖动不切换，confirm_s=0 本帧生效 |
| 控件 | 正确方向、clamp、生效速度，UNKNOWN/LOST 不变 |
| 指标手算 | 1 正确＋1 错误＋1 LOST 的评分准确率为 1/3；UNSCORABLE 单独排除 |
| 帧完整性 | 缺失、重复预测帧或重叠标签报错，不静默过滤 |
| 抽查框 | IoU 完全重合=1、不交=0，失败预测=0 |
| 视频闭环 | 合成视频输入 N 帧，输出 CSV/视频均 N 帧，状态字段正确 |

Windows 人工验收：摄像头权限、ROI 取消/确认、R、Q、EOF、writer 可播放、含空格路径、两种任务显示与交互、正式评估禁用 R。只对这些关键行为写测试，不追求覆盖率或复杂 CI。

必要错误处理限定为：输入打不开、首帧失败、空 ROI、非法参数组合、FPS 缺失、输出目录冲突、writer 失败、标签/帧不匹配。其他程序错误保留 traceback；资源在 finally 中释放。不使用 `except Exception: pass`。

## 8. 最终交付物与完成定义

### 8.1 软件交付包（Agent 主责，L 验收）

- 所有必做源代码和配置，命令行 --help 可用。
- 精确 requirements.txt、Windows 环境记录、README 与 roadmap。
- 所需模板、少量自动测试、明确标识的合成测试生成逻辑。
- 功能验收记录，包含执行日期、系统、命令、结果、未完成项。
- docs/progress.md 中各任务状态真实；无伪实现、未解释 TODO 或吞掉错误的占位代码。
- Git 不包含个人环境、原始视频、结果大文件或机器绝对路径；不改变 Git 作者来伪造学生独立开发。

### 8.2 每人课程提交包（个人数据责任）

```text
deliverables/<student>/
  submission_index.md          # 指向代码版本、目录和数据说明
  raw/                        # 本人 12 段原始素材
  clean/                      # 对应清洗素材
  annotations/                # 动作标注与抽查框
  manifest.csv
  cleaning_plan.csv
  cleaning_log.csv
  experiments/                # 7×2 次运行完整目录
  aggregate/                  # 总表和场景汇总
  report.md                   # 个人实验报告，课程另有格式要求时再转换
  demo.mp4                    # 约 1～2 分钟演示
```

报告包括：任务、算法流程、个人数据、清洗、参数、基线对比、指标、至少两个真实失败案例、局限、个人工作及 AI 辅助说明。截图、指标和贡献必须来自实际过程。

### 8.3 功能门槛与实验目标

硬门槛：两种任务能运行、数据来源独立、清洗可追溯、失败帧不误控、结果可复算、Windows 验证有证据。

建议实验目标：简单背景准确率≥85%，各类召回≥75%，抽查 IoU≥0.5 比例≥80%，640 宽算法 FPS≥15。这些是评估目标，不是可以伪造或删样本达成的发布门槛。未达到时给出真实结果、原因与已尝试调整即可；是否满足课程评分由教师判断。

## 9. Agent 工作记录模板

在 docs/progress.md 按里程碑维护下表，初始所有实现项为 TODO：

```markdown
| ID | 状态 | 主责 | 实际产物 | 验证命令/证据 | 待解决问题 |
|---|---|---|---|---|---|
| M0.1 | TODO | 李磊 | — | — | — |
```

每次阶段汇报仅写：已完成的具体功能、实际执行的验证、仍缺的外部条件、下一可执行任务。不得把“没有摄像头”作为停止全部编码的理由；也不得用自动测试通过代替实际摄像头验收。

建议提交按里程碑或清晰模块拆分，不制造一人一作者的虚假历史。是否推送/创建 PR 按实际用户授权执行，本 roadmap 不隐含发布到远端的权限。

## 10. 参考与设计依据

- [HTTSIC 开发仓库](https://github.com/Miusdy/HTTSIC)：实现目标仓库。
- [OpenCV Python 包安装说明](https://pypi.org/project/opencv-contrib-python/)：桌面 contrib、包冲突、Windows 导入问题（参考 1）。
- [OpenCV Tracker API](https://docs.opencv.org/4.x/d0/d0a/classcv_1_1Tracker.html)：init/update 返回值与失败含义（参考 2）。

本文的目录、任务分工、参数、排期和验收目标均为本课题实施设计，不代表上游项目默认配置或已完成的实验。
