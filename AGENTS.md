# HTTSIC 开发协作约定

## 任务范围与资料

- 先阅读本文件、`docs/roadmap.md`、`docs/progress.md`、`docs/environment.md`、`docs/contributions.md`，再检查相关代码及本地修改。下文简称 roadmap.md，当前实际位置为 docs/roadmap.md。
- 用户当前请求决定本次工作范围。文档中的“完整实现”“按里程碑开发”是项目规划，不自动授权在一次环境准备任务中实现整个项目。
- `docs/手部跟踪与交互控制_开发文档.md` 用于理解课题背景；技术冲突以 `roadmap.md` 为准。不要照抄旧文档的 macOS 解释器路径、旧 CLI、control/render 文件结构或旧评估口径。
- 保留用户已有文件和有效实现。不要因为规划表里有文件名就批量生成占位文件。
- 当前环境准备已完成；实际开发状态以 `docs/progress.md` 为准。使用 Git 前先检查是否存在 `.git`，不要假设当前目录已经克隆远端。

## 当前开发身份与责任范围

- 用户已明确本人为 **李磊**，项目标识 `lilei`。本工作线仅承担 roadmap 中 `[L]`、`[P:李磊]`，以及联合任务中属于李磊的部分。此约定随项目接力保留，直到用户明确变更身份或分工。
- 李磊负责整体框架、环境与配置、`main.py`、`tracking.py`、`motion.py`、`video_io.py`、`result_io.py`、`prepare_data.py`、`evaluate.py`、两种任务配置、核心测试，以及 roadmap 指定的进度、环境、验收和贡献记录。
- **CSRT 接入与远近判断核心仍属于李磊的框架职责**，不能把“只做李磊部分”误解为只实现 KCF。徐文杰的个人 CSRT 数据、调参、正式实验和报告仍由徐文杰负责。
- 不主动实现或修改徐文杰主责的 `widgets.py`、`overlay.py`、`plots.py`、`record.py`、`scripts/check_environment.py`、`tests/test_widgets.py`、README、采集指南及模板。可阅读、调用和验证其已有组件；发现缺失或接口问题时记录交接事项，继续不依赖它的李磊任务，不自行接管。
- 个人素材、标注、实验和交付只处理 `lilei` 范围，不替徐文杰生成个人成果。联调和共享框架验证可覆盖两种 task，但不能算成徐文杰的个人正式实验。
- 身份明确之前，为环境准备生成的 `scripts/check_environment.py` 保留原有成果与 AI 辅助记录；它仍属 roadmap 的徐文杰模块，不追溯改写为李磊或徐文杰本人独立编写。

## 每次代码提交的身份记录

- 每次 Git 代码提交的标题必须带 `[李磊]`，正文必须明确开发人员、任务/模块、实际改动、验证结果及真实 AI 辅助情况。代码交付说明和 PR 描述也要明确写出“开发人员：李磊”。
- 提交信息使用以下格式，填写实际内容，不把示例当成已完成工作：

```text
[李磊] <类型>: <具体改动>

开发人员：李磊（lilei）
任务/模块：<roadmap 任务 ID 与模块>
改动：<本次实际实现>
验证：<已执行命令及结果；未验证项如实说明>
AI 辅助：<本次 Codex 实际参与内容；无则写无>
```

- 同步维护 `docs/contributions.md`，区分模块责任、实际实现、AI 辅助和人工验收，不能把代理完成的检查记成李磊已亲自验收。
- Git author/committer 使用真实身份配置。提交前检查仓库级 `user.name`、`user.email`；用户名可按已确认身份李磊设置，邮箱只能使用用户提供或已确认属于本人的真实邮箱，不编造地址，不冒用徐文杰身份，不改写历史作者或全局 Git 配置。
- 2026-11-14 M0 开发已初始化本地 Git 仓库（main），用户随后明确授权提交并推送本次变更到 Miusdy/HTTSIC。后续发布仍以用户授权为准。实际提交时必须遵守上述格式；身份信息缺失时保留已完成改动，并明确说明缺少的信息。

## 产品与实现边界

- Windows 原生 Python 桌面程序，单输入、单手、首帧手动 ROI。
- 李磊：KCF＋横向位移，LEFT/RIGHT/STILL 驱动虚拟滑块。
- 徐文杰：CSRT＋框面积变化，APPROACH/AWAY/STILL 驱动虚拟圆。
- UNKNOWN 表示历史不足，LOST 表示本帧跟踪无效；二者冻结控件。
- 面积变化表示运动趋势，不能表述为厘米距离；tracker 返回成功不能称为定位正确。
- 只用 OpenCV contrib、NumPy、matplotlib 和 Python 标准库。CLI 用 argparse，测试用 unittest，路径用 pathlib。
- 不主动引入 MediaPipe、深度学习训练、GPU、复杂 GUI、网页、数据库、系统鼠标键盘控制、自动重连、插件框架、Docker 或 WSL。

## 本地环境与命令

- 使用现有 Miniconda base，不主动新建 venv/virtualenv/conda 环境，不整体升级或降级 base。
- 本机实际验证为 Python **3.14.10 x64**，并非 roadmap 建议的 3.11。保留已验证解释器；该结果不证明其他 Python 版本或第二台机器兼容。
- 精确依赖见 `requirements.txt`：OpenCV contrib 4.14.0.94、NumPy 2.5.4、matplotlib 3.11.2。只保留一种提供 cv2 的分发包，不能混装普通版或 headless。
- base 安装目录只读，项目依赖通过该解释器的 `-m pip --user` 安装到用户包目录；用户级 `PYTHONUSERBASE` 已设为 `%USERPROFILE%\.python-userbase`。这不创建新解释器环境。
- 机器路径、VS Code 设置和原始环境证据放在被忽略的 `.local/`、`.vscode/`、`.env`，不要把个人绝对路径写入业务代码。
- 所有命令从项目根目录在 PowerShell 执行。每个新会话先加载本机配置，避免旧进程未继承环境变量：

```powershell
. .\.local\use-environment.ps1
& $ProjectPython -c "import sys, site; print(sys.executable); print(site.getusersitepackages())"
& $ProjectPython -m pip check
& $ProjectPython scripts/check_environment.py
```

- `.local/use-environment.ps1` 设置 `$ProjectPython`、`PYTHONUSERBASE`、`PYTHONUTF8=1`；必须点源加载。不要覆盖 HOME、CODEX_HOME 等系统变量。
- 另一台机器没有此本地文件时，先查找自己的 base 解释器，再设置 `$ProjectPython`。不要直接复制本机路径。安装前检查已有包和冲突：

```powershell
& $ProjectPython -m pip install --only-binary=:all: -r requirements.txt
& $ProjectPython -m pip check
```

- 仅当 base 不可写且 user site 已启用时追加 `--user`；不要自动删除其他项目依赖。安装失败时报告实际版本冲突，不静默源码编译。
- VS Code 解释器应与命令行一致。现有窗口需重开终端以加载环境；已有解释器选择可能覆盖默认设置，应检查实际 `sys.executable`。

## 环境复验

```powershell
& $ProjectPython scripts/check_environment.py --codecs --plot
& $ProjectPython scripts/check_environment.py --gui --roi
& $ProjectPython scripts/check_environment.py --camera 0
# 保留新一轮证据时使用新的文件名，不能覆盖旧报告：
& $ProjectPython scripts/check_environment.py --codecs --plot --report .local/environment-recheck.json
```

- 默认只检查版本、分发包唯一性以及 KCF/CSRT 创建、初始化和单帧更新；额外检查由参数明确启用。
- `--gui --roi`：关闭显示窗口，拖拽选择 ROI 后按 Enter，再在下一窗口按 Esc 取消。中文输入法可能截获 Q/R/C；验证字母键前切换英文输入。
- `--camera` 只读取 5 帧，既不显示也不保存；如需指定后端用 `--camera-backend auto|dshow|msmf`，不自动遍历重试。
- 编码检查使用临时 synthetic 视频，mp4v/MP4 与 MJPG/AVI 均需重新打开、逐帧解码并检查帧数；临时产物自动清理。
- GUI 通过实际 Windows 窗口验证。导入成功、合成测试成功、摄像头可读和真实手部实验有效是不同结论。

## 后续代码组织与契约

- 遵循 roadmap 第 3、4 节，模块放根目录，可直接导入，不增加抽象目录层级。
- `main.py` 是唯一跟踪入口；tracking 管 tracker，motion 管判断，video_io 管输入与视频输出，result_io 管 CSV/JSON/事件。
- widgets/overlay/plots 只接收数据，不打开摄像头、不创建 tracker、不决定动作标签；evaluate 算指标，plots 只画图。
- `create_tracker(task)`、`MotionJudge.update/reset` 及各显示函数的签名保持 roadmap 约定。
- bbox 固定 `(x,y,w,h)`，坐标属于等比例缩放后的非镜像画面，宽高满足编码需要；第一版 `mirror=true` 明确报错。
- 跟踪器只接收原始未绘制 frame；overlay 内部复制后再画控件。
- `tracker.init()` 返回 None 不代表失败。首帧播种历史并输出 UNKNOWN。
- 视频时间使用 `frame_idx / fps`，摄像头读帧后立即取单调时钟；处理耗时不作为动作时间。
- EMA 后取不晚于 `t-window_s` 的最近参考样本；CSRT 用滑动面积比，不能永久比较首帧。
- 丢失时清空历史、框与特征留空、冻结控件；恢复后重新预热。ROI 暂停不计控制 dt。
- CLI 必须有 `--help`；`--camera/--video` 互斥；`--roi` 接四个整数；`--no-display` 要求视频＋显式 ROI；`--eval` 仅视频且禁用 R。
- 取消重选保留旧 tracker/控件但重置历史与 dt；成功重选重建 tracker 并记录事件。
- 结果目录非空则拒绝覆盖；视频只在自然 EOF 时标 completed；失败/中断如实记录；资源在 finally 中释放，其他编程错误保留 traceback。

## 数据与评估可信度

- UTF-8 文本；CSV 写 `encoding="utf-8-sig", newline=""`，读 utf-8-sig；JSON 不可计算值用 null，不写 NaN。
- 所有处理帧均输出一行 CSV 和一帧视频，包括初始化、LOST、UNKNOWN；预测与视频帧数、索引必须一致。
- `run.json` 保存生效配置、版本、ROI、输入、完成状态；`events.csv` 即使为空也保留表头。具体字段按 roadmap 第 4.5 节。
- baseline 只覆盖 `ema_alpha=1.0`、`confirm_s=0.0`；与 improved 共用冻结后的 `eval_warmup_s`（默认 0.4），保证评分帧集合一致。
- 只排除起始固定预热及 UNSCORABLE；后续 LOST/UNKNOWN 算错误。混淆矩阵保留 3 个真值行、5 个预测列。
- 正式评估拒绝不完整运行、缺失/重复帧、标签空洞/重叠、reset 和 clean_id 不匹配；不能内连接后悄悄丢帧。
- 总体准确率以汇总分子/分母计算；FPS 为 `1000/mean(processing_ms)`；缺失类别、零分母用 null 并报告计数。
- 两人独立采集、清洗、标注。原始素材只读，清洗计划与实际日志分离，禁止根据算法效果删困难样本。
- synthetic 仅用于软件验证，不得当成个人实拍、人工真值或课程实验。不得伪造指标、贡献、验证日志或 Git 身份。

## 实施与交付

- 用户授权业务开发后，按 M0→M1→M2→M3→M4→M5→M6 的依赖顺序推进李磊负责的任务，每个阶段更新 `docs/progress.md`。全项目路线图不代表本工作线承担徐文杰任务；跨负责人依赖须记录交接状态。
- 状态只用 TODO、IN_PROGRESS、DONE、BLOCKED_EXTERNAL。DONE 必须有实际验证证据；外部缺件仅阻塞相关项。
- 少量关键测试覆盖时间窗口/EMA/确认/reset、控件冻结与边界、评估手算与帧完整性、合成视频闭环。相关测试文件实现后运行：

```powershell
& $ProjectPython -m unittest discover -s tests -v
```

- M1 已有 tests/test_pipeline.py 的 15 项业务测试；不把“发现 0 个测试”记为通过。M1 synthetic Q/EOF 和原生 ROI 已验证，真实手部短片、CSRT 真实尺度变化、M2 的 R/控件集成、第二台 Windows 与个人课程数据仍需单独验收，证据见 docs/acceptance.md。
- 实际主责遵循 roadmap；AI 辅助如实记录，不伪造两人的独立开发历史。不要自动启动多代理。
- 个人视频、结果、交付包、环境与缓存不提交 Git。远端发布、推送、PR 以用户授权为准，文档中的仓库链接不构成发布授权。
