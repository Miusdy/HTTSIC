# Windows 开发环境记录

核验日期：2026-11-14，Asia/Shanghai。目标：为后续 HTTSIC 开发准备本机工具链。

## 扫描结果与选择

| 项目 | 本机实际结果 |
|---|---|
| 系统 | Windows 11 家庭版中文版，x64，10.0.26300 |
| CPU | Intel Core i7-14650HX |
| 内存 / 磁盘 | 可见内存约 31.7 GiB；扫描时 C 盘空闲约 474 GiB |
| PowerShell | 7.6.9 |
| Git | 2.56.1.windows.1 |
| Conda | Miniconda base，conda 26.9.4；没有创建新环境 |
| Python | CPython 3.14.10，64 位，Anaconda 构建 |
| VS Code | 1.144.0 x64 |
| 摄像头枚举 | HD Webcam、IR Camera，系统设备状态 OK |
| 工作目录初始内容 | 仅 roadmap.md 与开发文档；没有 .git、代码或旧 AGENTS.md |

roadmap 推荐 Python 3.11，并允许先验证已有解释器。本机保留既有 3.14.10，经 Windows 二进制 wheel 安装和下述实测后采用；没有将推荐值伪装成本机版本，也不据此宣称支持所有 Python 版本。

## 安装及本机配置

最初缺少全部三个直接依赖。安装并验证后锁定：

| 包 | 版本 |
|---|---|
| opencv-contrib-python | 4.14.0.94（cv2 4.14.0，WIN32UI） |
| numpy | 2.5.4 |
| matplotlib | 3.11.2 |

通过现有 base 的 `-m pip install --user --only-binary=:all:` 安装；所需子依赖为 contourpy、cycler、fonttools、kiwisolver、pillow、pyparsing、python-dateutil、tzdata，packaging 已存在。没有批量升级 base、安装其他 OpenCV 分发包或添加编译工具链。直接依赖精确写入根目录 requirements.txt；未将整个 base freeze 写入项目。

base 安装目录对当前用户不可写。首次默认用户安装出现桌面应用 LocalCache/Roaming 重定向，因此最终改用 `%USERPROFILE%\.python-userbase`，并持久设置用户级 `PYTHONUSERBASE`。最终三个模块均从该目录的 `Python314/site-packages` 导入。原应用缓存中的首次安装副本未作为最终运行环境，也未清理用户缓存。该变量原先未设置；切换前用户 site 中只有本次新增的 11 个包。

该设置会改变此 Windows 用户后续 Python 进程的用户包根目录；不会改变 base 解释器或其系统 site-packages。以后使用其他 Python 版本时，其用户包子目录需独立安装。旧进程不会自动刷新继承环境，先点源本机配置或重启相应终端/IDE。

补装 VS Code Python 2026.10.0，以及其随附的 Pylance 2026.4.1、debugpy 2026.6.0、Python Environments 1.42.0。本机 `.vscode/settings.json` 指定已验证 base 解释器、终端用户包目录及 UTF-8；`.env` 为 Python 扩展提供相同变量。此轮验证了扩展安装与配置文件，未把 IDE 调试会话列为已验收功能。

本机路径和完整原始证据保存在 `.local/`（被 .gitignore 排除），避免提交个人绝对路径。可直接运行：

```powershell
. .\.local\use-environment.ps1
& $ProjectPython scripts/check_environment.py
& $ProjectPython -m pip check
```

对已有只读 base 重新安装本项目依赖：

```powershell
. .\.local\use-environment.ps1
& $ProjectPython -m pip install --user --only-binary=:all: -r requirements.txt
```

## 最终验证证据

完整报告：`.local/environment-final.json`，启动时间 `2026-11-14T12:22:01+08:00`。先前扫描报告保留以便区分最终安装路径。

执行命令：

```powershell
. .\.local\use-environment.ps1
& $ProjectPython scripts/check_environment.py --codecs --plot --camera 0 --gui --roi --report .local/environment-final.json
& $ProjectPython -m pip check
& $ProjectPython scripts/check_environment.py --help
code --list-extensions --show-versions
```

上述报告已存在；复验时换用新的 `--report` 路径。

| 检查 | 实际结果 |
|---|---|
| Python 包导入 / DLL | cv2、NumPy、matplotlib 正常，无 DLL 导入错误 |
| OpenCV 分发包 | 仅桌面 contrib；无普通版/headless 叠加 |
| KCF / CSRT | synthetic 640×480 图像，两者 init 返回 None、update 返回 true 和有效 160×160 框 |
| mp4v/MP4 | 640×480、15 FPS，写 12 帧后逐帧解码 12 帧，FPS 一致 |
| MJPG/AVI | 640×480、15 FPS，写 12 帧后逐帧解码 12 帧，FPS 一致 |
| 空格路径 | 临时目录及视频文件名包含空格，读写通过 |
| matplotlib | Agg 输出临时 PNG，由 OpenCV 解码为 640×480 |
| 摄像头 0 | auto 选择 MSMF；连续 5 帧，640×480×3，报告 FPS=30；未保存或显示图像 |
| imshow | 原生 Windows 窗口实际显示 synthetic 图像，通过标题栏关闭按钮退出 |
| selectROI 确认 | Computer Use 鼠标拖拽并 Enter；实际返回 [220,141,160,160] |
| selectROI 取消 | Esc 返回 [0,0,0,0]；进程正常退出 |
| 依赖一致性 | pip check 输出 No broken requirements found |
| CLI 帮助 | --help 正常退出并列出可选检查参数 |

临时视频和图像由 TemporaryDirectory 清理。GUI 通过 Computer Use 观察并操作，不是无界面模拟，也不是学生本人手动验收。摄像头报告 FPS 是设备元数据，不能解释为实测性能或稳定采集率。

实际发现并处理的问题：

- 中文输入法会截获 C 等字母键；ROI 取消使用 Esc 验证成功。之后验证 Q/R 时先切英文输入。
- pip show 的长许可证文本在本机 GBK 输出中触发 UnicodeEncodeError；本地会话及 IDE 配置启用 `PYTHONUTF8=1` 后，同一命令正常运行。文件编码仍应由代码显式指定。
- f2py、fonttools 等辅助命令目录不在 PATH，项目不调用这些可执行文件，故没有扩大 PATH；pip 始终通过指定解释器调用。

## 验证边界与第二台机器

本机开发所需软件与基础设备接口已就绪。第二台 Windows、两位学生各自的解释器、真实手部短片跟踪、CSRT 尺度曲线、业务程序 Q/R/EOF、完整课程数据与评估尚未验证；不得将本记录写成项目整体验收完成。

另一台机器需重新扫描自己的 base，安装 requirements.txt，再执行 API、编码、GUI/ROI、摄像头检查，记录准确 Python/Windows/包版本和证据。当前锁定版本只证明本机组合可用。

依据：[OpenCV 桌面包与分发包互斥说明](https://pypi.org/project/opencv-contrib-python/)、[Python 用户包目录与 PYTHONUSERBASE](https://docs.python.org/3/library/site.html)、[VS Code Python 环境](https://code.visualstudio.com/docs/python/environments)。版本和检查结果以本机输出为证据。

## M0 本机复验与人员环境交接（2026-11-14）

开发人员：李磊（lilei）；本轮由 Codex 执行命令和整理证据，尚未记录李磊亲自验收。

| 人员 | 解释器与本地配置 | 当前证据 |
|---|---|---|
| 李磊 | 现有 Miniconda base，CPython 3.14.10 x64；实际路径见被忽略的 .local/use-environment.ps1 及报告 executable 字段 | 本机 Windows API、GUI/ROI、摄像头和编码证据齐备 |
| 徐文杰 | 尚未提供本人准确 Python 版本、位数及解释器来源/路径 | BLOCKED_EXTERNAL；不能以李磊本机记录代替 |

本轮实际执行：

```powershell
. .\.local\use-environment.ps1
& $ProjectPython -c "import sys, site; print(sys.executable); print(site.getusersitepackages())"
& $ProjectPython -m pip check
& $ProjectPython scripts/check_environment.py
& $ProjectPython scripts/check_environment.py --codecs --plot --camera 0 --report .local/environment-m0-recheck.json
```

新报告时间为 `2026-11-14T12:35:09+08:00`，旧报告均保留。结果：pip check 无依赖冲突；KCF/CSRT 的 init 均返回 None、update 均成功且框有效；mp4v/MP4 与 MJPG/AVI 均写入并逐帧读回 12 帧（15 FPS）；绘图 PNG 可解码；摄像头 0 通过 MSMF 连读 5 帧，640×480，不显示、不保存。未安装、升级或移除任何包。GUI/ROI 未重复操作，沿用同日 `.local/environment-final.json` 的真实桌面验证，详见上表。

基础配置与忽略规则证据为 `.local/m0-foundation-check.json`（12:35:40+08:00）：Python 从 roadmap 4.3 提取 JSON，与 kcf/csrt 配置逐项比较，各 12 字段一致；镜像为 false、宽度为偶数、共同预热覆盖窗口与确认时间；通过 importlib.metadata 核对三个锁定版本；用 `git check-ignore --no-index -q` 验证 11 个排除路径和 6 个应保留路径（探针路径不代表真实数据文件）。两份配置仍是开发默认值，没有实拍调参结论。

检查当前及祖先目录均无 Git 元数据后执行 `git init -b main`。目前仅本地仓库，无远端、暂存或提交；未设置或改写 Git 作者身份。`.gitignore` 已覆盖环境、缓存、数据、结果、交付包，并额外排除散落的 MP4/AVI/MOV/MKV/WMV（含大小写）视频。`git status --short --untracked-files=all` 中未出现本地环境证据或个人数据。

交接要求：徐文杰提供本人实际 base 解释器版本/位数及 Windows 环境记录；机器绝对路径仅放本地证据。第二台 Windows 按本文命令另存报告，完整复验归入 M6.2。本机验证完成不等于两台机器兼容或两位学生均已人工验收。

## M1 环境复核与外部设备状态（2026-11-16）

开发人员：李磊（lilei）。Codex 在本机点源 `.local/use-environment.ps1`，复核解释器/用户包路径，执行 `-m pip check` 与 `scripts/check_environment.py`。结果仍为 CPython 3.14.10 x64、唯一桌面 contrib 4.14.0.94、NumPy 2.5.4、matplotlib 3.11.2；pip check 无冲突，KCF/CSRT synthetic init/update 通过。未安装、升级、卸载依赖或改变环境设置。

用户本轮说明：**徐文杰摄像头设备不可用，暂时没做调整**。本人准确解释器信息仍未提供；没有推断设备故障原因或代替本人验收，也没有尝试修改第二台设备。M0-PAIR 保持 BLOCKED_EXTERNAL，本机软件开发继续。

M1 业务窗口已通过 Computer Use 在 Windows 上用 synthetic 视频实际检查 ROI 确认/取消、两种 tracker 框显示及 Q 退出。GUI 日志见 `.local/m1-20261116/` 和 `docs/acceptance.md`。中文输入法再次截获 q，切换英文后释放该键并退出；后续使用快捷键应先切英文。新业务程序未进行真实摄像头/手部试验，原 M0 的五帧摄像头探测不能替代此验收。

## M2.1 环境复核（2026-11-16）

开发人员：李磊（lilei）。Codex 点源现有本机配置，核对解释器及 user site，运行 pip check 和默认环境检查；仍为 CPython 3.14.10 x64、唯一桌面 contrib 4.14.0.94、NumPy 2.5.4、matplotlib 3.11.2，无依赖冲突，KCF/CSRT synthetic init/update 均通过。证据另存 `.local/m21-20261116-114226/environment.json` 与 `verification.txt`，未覆盖旧报告。没有安装/升级包、修改环境、打开摄像头或重复 GUI 验收；第二台机器状态未新增证据。

同日 M2.1 提交前再次复核上述环境与 pip check，结果一致；新报告为 `.local/m21-precommit-20261116-114547/environment.json`，命令日志为同目录 verification.txt。未改变环境或扩大实机验收结论。

## M3.1 环境复核（2026-11-17）

开发人员：李磊（lilei）。Codex 点源现有 `.local/use-environment.ps1`，核对解释器与用户包路径，执行 pip check 和默认环境检查。仍为 CPython 3.14.10 x64、唯一桌面 contrib 4.14.0.94、NumPy 2.5.4、matplotlib 3.11.2；无依赖冲突，两种 tracker 的 synthetic init/update 通过。报告另存 `.local/m31-20261117-102014/environment.json`，未覆盖旧证据。没有安装/升级包或修改环境配置；新结果模块通过 MP4/AVI 的实际编解码测试，未新增 GUI、摄像头、第二台机器或学生本人验收结论。

同日提交前复核结果一致，另存 `.local/m31-precommit-20261117-102304/environment.json`、python.txt、pip-check.txt；没有修改依赖或环境。

## M3.2 环境复核（2026-11-17）

开发人员：李磊（lilei）。Codex 点源本机配置，复核解释器与 user site，并执行 pip check、默认环境检查；版本与 M3.1 相同，无依赖冲突，两种 tracker 的 synthetic init/update 通过。证据另存 `.local/m32-20261117-103006/environment.json`，旧报告保留。没有安装或升级依赖、修改环境、打开真实摄像头或重复原生 GUI 验收。M3.2 的 49 项测试包含实际 synthetic 编解码和模拟摄像头生命周期，不能代替真实设备/第二台机器验收。

同日 M3.2 提交前复验解释器、用户包路径、pip check 与默认 API 检查通过，证据另存 `.local/m32-precommit-20261117-103241/`；没有改变依赖或环境设置。

## M3.3 环境复核（2026-11-17）

开发人员：李磊（lilei）。Codex 点源现有本机配置，核对解释器与 user site，执行 pip check、默认环境 API 检查及 main.py --help，均通过。仍为 CPython 3.14.10 x64、唯一桌面 contrib 4.14.0.94、NumPy 2.5.4、matplotlib 3.11.2；未安装/升级依赖或更改环境。新证据 `.local/m33-20261117-103641/`，旧报告保留。51 项测试包括两种真实 tracker 的独立进程重跑和实际 MP4/AVI 解码；这些均是 synthetic 软件验证，不新增真实设备、GUI 或第二台机器结论。

M3.3 提交前复核（2026-11-17）：51 项 unittest、pip check、默认环境 API 检查和 main.py --help 再次通过；证据另存 `.local/m33-precommit-20261117-103912/`。未改变依赖或环境，未新增实拍、GUI、第二台 Windows 或学生本人验收。

## M4.2 环境复核（2026-11-17）

开发人员：李磊（lilei）。Codex 点源本机配置，核对解释器/user site，执行 pip check 和默认 tracker API 检查，仍为 CPython 3.14.10 x64、唯一桌面 contrib 4.14.0.94、NumPy 2.5.4、matplotlib 3.11.2；无依赖冲突。证据 `.local/m42-20261117-160015/`。没有安装/升级包或修改环境；清洗工具在临时 synthetic AVI/MP4 上实际编解码验证通过，未新增 GUI、真实摄像头或第二台机器验收。

M4.2 提交前复核（2026-11-17）：Codex 对照契约审查实现、9 项新增测试和文档，未发现阻塞本次提交的问题；重新执行全量 60 项 unittest、pip check、默认环境 API 检查及 prepare_data.py --help，全部通过。证据另存 .local/m42-precommit-20261117-160257/，旧报告保留。未修改依赖或环境，未新增实拍、GUI、第二台 Windows 或学生本人验收。


## M5.1 环境复核（2026-11-17）

开发人员：李磊（lilei）。Codex 点源现有 .local/use-environment.ps1，核对解释器/user site，执行 pip check 和默认环境 API 检查；仍为 CPython 3.14.10 x64、唯一桌面 contrib 4.14.0.94、NumPy 2.5.4、matplotlib 3.11.2，无依赖冲突。证据 .local/m51-20261117-160540/environment.json、python.txt、pip-check.txt。evaluate.py --help、main.py --help 和全量 74 项 unittest 通过。没有安装/升级依赖、修改环境或新增真实摄像头、GUI、第二台 Windows 验收。


M5.1 提交前复核（2026-11-17）：Codex 对照契约复核评估实现、variant 接入、14 项新增测试和文档，未发现阻塞本次提交的问题；重新执行全量 74 项 unittest、pip check、默认环境 API 检查及 evaluate.py/main.py --help，全部通过。证据另存 .local/m51-precommit-20261117-161408/，保留旧报告。未修改依赖或环境，未新增实拍、学生本人或第二台 Windows 验收。

## M5.4 自动检查环境复核（2026-11-17）

开发人员：李磊（lilei）。Codex 点源现有本机配置，核对解释器/user site，运行 pip check 和默认环境 API 检查；仍为 CPython 3.14.10 x64、唯一桌面 contrib 4.14.0.94、NumPy 2.5.4、matplotlib 3.11.2，无依赖冲突。82 项 unittest、main.py/evaluate.py --help 通过，证据 .local/m54-20261117-161711/。未安装/升级依赖或修改环境，未新增 GUI、摄像头、第二台 Windows 或学生本人验收。

M5.4 自动检查提交前复核（2026-11-17）：Codex 审查配置派生、成对审计、8 项新增测试及文档边界，未发现阻塞本次提交的问题；重新执行全量 82 项 unittest、pip check、默认环境 API 检查及 main.py/evaluate.py --help，全部通过。证据另存 .local/m54-precommit-20261117-162314/，保留旧报告。未修改依赖或环境，未新增实拍、学生本人或第二台 Windows 验收。


## M2.3-CORE 环境复核（2026-11-18）

开发人员：李磊（lilei）。Codex 点源现有本机配置，复核解释器与用户包路径；pip check、默认 KCF/CSRT API 检查、main.py --help 和 87 项 unittest 通过。版本仍为 CPython 3.14.10 x64、唯一桌面 contrib 4.14.0.94、NumPy 2.5.4、matplotlib 3.11.2。证据 .local/m23-core-20261118-203208/。没有安装或修改环境，没有新增真实摄像头、原生 GUI、第二台 Windows 或学生本人验收。

M2.3-CORE 提交前复核（2026-11-18）：Codex 复核重选/取消逻辑、5 项新增测试和文档边界，未发现阻塞本次提交的问题；重新执行全量 87 项 unittest、pip check、默认环境 API 与 main.py --help，全部通过。证据另存 .local/m23-precommit-20261118-203342/，旧报告保留。没有新增原生 R、实拍、控件或第二台 Windows 验收。


## M6.2 本机复验与第二台交接（2026-11-18）

开发人员：李磊（lilei）。本机基线 f9cd330；证据 .local/m62-20261118/。仍为 Windows 11 x64（10.0.26300）、CPython 3.14.10、contrib 4.14.0.94、NumPy 2.5.4、matplotlib 3.11.2。pip check、双 tracker、两类视频编码、绘图、摄像头 0 的 5 帧读取及 87 项测试通过；未安装/升级依赖。KCF/CSRT 原生 R 确认/取消及 Q、首次 ROI 确认/取消新增证据见 acceptance.md 的 M6.2 表。摄像头图像未显示或保存；GUI 使用合成视频。

| 机器 | 解释器/环境 | 软件检查 | 原生交互 | 结论 |
|---|---|---|---|---|
| 李磊本机 | 上述实际版本；路径仅见 .local 报告 | 本轮 87 项测试及依赖/API/编码/绘图通过 | 本轮双 task R/Q、首次 ROI 通过；摄像头仅探测 | 当前诊断范围 DONE，完整产品仍待组件/实拍 |
| 第二台 Windows | 未提供版本、位数、base 来源 | 未取得执行报告 | 未取得本轮证据；先前摄像头不可用 | BLOCKED_EXTERNAL，不能复制本机结论 |

### 第二台执行步骤（尚未在第二台执行）

由该机器操作者从项目根目录执行。先确认所用源码 commit，并在已有 Miniconda/Anaconda base 的 PowerShell 中确定解释器；无 conda 命令时手动将 ProjectPython 设为该机器实际 base python.exe。不得复制本机绝对路径或新建环境。

```powershell
# 若 conda 已初始化，先 conda activate base，再检查解释器来源。
$ProjectPython = (Get-Command python).Source
& $ProjectPython -c "import sys,platform,site; print(sys.executable); print(sys.version); print(platform.platform()); print(platform.architecture()); print(site.ENABLE_USER_SITE); print(site.getusersitepackages())"
& $ProjectPython -m pip list --format=json
git rev-parse HEAD
```

确认只有一种 cv2 分发包且确为桌面 contrib。若依赖缺失，在检查冲突后执行下列安装；仅当 base 不可写且 user site 已启用时追加 --user。安装失败保留具体错误，不整体升级 base、不删除其他项目依赖、不改为源码编译。

```powershell
& $ProjectPython -m pip install --only-binary=:all: -r requirements.txt
```

每次新建证据目录，不覆盖旧报告；各命令退出码非零时记录失败原因，不能将后续成功输出当作整批成功。

```powershell
$RecheckDir = Join-Path '.local' ('second-windows-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
New-Item -ItemType Directory -Path $RecheckDir -ErrorAction Stop | Out-Null
& $ProjectPython -c "import sys,platform,site; print(sys.executable); print(sys.version); print(platform.platform()); print(platform.architecture()); print(site.getusersitepackages())" > "$RecheckDir/python.txt"
git rev-parse HEAD > "$RecheckDir/commit.txt"
& $ProjectPython -m pip check > "$RecheckDir/pip-check.txt"
& $ProjectPython scripts/check_environment.py --codecs --plot --report "$RecheckDir/software.json"
& $ProjectPython -m unittest discover -s tests -v *> "$RecheckDir/unittest.txt"
& $ProjectPython scripts/check_environment.py --gui --roi --report "$RecheckDir/gui.json"
& $ProjectPython scripts/check_environment.py --camera 0 --report "$RecheckDir/camera.json"
```

GUI 操作：关闭首个显示窗口，拖拽 ROI 并 Enter，在取消窗口按 Esc。摄像头命令只读取 5 帧，不显示、不保存；设备不可用时不自动遍历后端或修改权限设置，保存失败信息并保留该项阻塞。随后按 acceptance.md 的合成视频步骤，用本机的新路径执行两种 task 的首次 ROI、R 确认/取消、Q，检查 events、run 状态、预测/解码数量；完整控件和 --eval 等组件到位后再测。

交接需记录：操作者、执行日期、Windows/Python/包版本、commit、每项命令及退出码、GUI 实际操作与结果、设备异常、报告路径。原始绝对路径及报告留在被忽略的 .local；汇总只写脱敏版本和结果。由李磊核对后更新两台机器表，Codex 可辅助核查但不得代填第二台结果或学生本人验收。第二台 Python 若不同，只记录该实际组合，不据本机结果推断兼容。

## PR #3 软件修复环境复验（2026-11-23）

开发人员：李磊（lilei）；Codex 在独立修复工作树加载既有本机配置，使用原 Miniconda base Python 3.14.10 x64 和精确依赖，未安装或变更环境。pip check、双 tracker API、mp4v/MP4、MJPG/AVI 逐帧解码及绘图通过；202 项 unittest 和 main.py/record.py --help 通过。报告位于该工作树 .local/pr3-fix-environment.json，测试日志 .local/pr3-fix-tests.txt。本轮未打开真实摄像头或原生 GUI，不能替代实拍或第二台机器证据。

## HIK 2K Camera 检测（2026-11-23）

开发人员：李磊（lilei）；Codex 调用已有组件执行检测，未记录学生本人验收。Windows PnP 识别 HIK 2K Camera，状态 OK；DirectShow 枚举确认当前索引 1 为 HIK，索引 0 为 HD Webcam。索引可能随设备连接变化，不能把 PnP 列表顺序当成 OpenCV 索引。

执行 `scripts/check_environment.py --camera 1 --camera-backend dshow --report .local/hik-camera-20261123-1045/camera.json`，退出码 0；DSHOW 连续读取 5 帧，实际尺寸 640×480、3 通道，未显示或保存图像，资源由既有组件释放。设备报告 FPS=0.0，表示本轮未获得有效帧率元数据，不表示实际采集率为零。该脚本主动请求 640×480，本轮不验证 2K 模式、持续采集率或手部跟踪效果。

本轮 pip check、默认环境 API 检查通过；Python/依赖版本与原记录一致，未安装或修改依赖、未修改业务代码或环境检测脚本。原始证据：`.local/hik-camera-20261123-1045/devices.json`、`pnp.json`、`camera.json`。未提交或推送。

## P0 环境与真实录制复验（2026-11-24）

开发人员：李磊（lilei）。沿用现有 base CPython 3.14.10 / contrib 4.14.0.94 / NumPy 2.5.4 / matplotlib 3.11.2；没有新建环境或改依赖。pip check、双 tracker API、MP4/AVI 写入后逐帧读回及绘图通过，证据 .local/p0-20261124/environment.json。完整控件原生窗口验证见 acceptance.md。

用户配合出镜，Codex 调用既有 record.py，以 --camera 1 --backend dshow --seconds 20 录制两段本人工程素材。横移 597 帧、墙钟 20.004 秒、实测 29.844 FPS；远近 600 帧、墙钟 20.026 秒、实测 29.961 FPS。实际为 640×480 彩色、MJPG/AVI、写出 30 FPS；不宣称验证 2K 模式。原片/结果只留本机，保留 raw 哈希与全部尝试。旧五帧探测 FPS=0.0 记录不改写；本轮采集率来自帧数/墙钟，而非设备报告 FPS。

第二台 Windows 状态未新增证据。本轮 HIK 旧记录随同步完整保留并纳入用户授权的本次文档提交，历史“未提交”描述仅指当时状态。
