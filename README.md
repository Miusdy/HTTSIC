# HTTSIC — 手部跟踪与交互控制

Windows 原生 Python 桌面程序：单摄像头输入、单手、首帧手动 ROI。KCF 跟踪横向位移驱动虚拟滑块（LEFT / RIGHT / STILL），CSRT 跟踪框面积变化驱动虚拟圆（APPROACH / AWAY / STILL）。

## 当前状态

| 模块 | 文件 | 状态 |
|---|---|---|
| 配置与校验 | `config/*.json`、`main.load_config` | 完成 |
| 视频输入输出 | `video_io.py` | 完成 |
| 跟踪器封装 | `tracking.py` | 完成 |
| 动作判定 | `motion.py` | 完成 |
| 结果保存 | `result_io.py` | 完成 |
| 数据清洗 | `prepare_data.py` | 完成 |
| 评估与汇总 | `evaluate.py` | 完成 |
| 控件逻辑与绘制 | `widgets.py` | 完成，已接入主循环 |
| 画面叠加 | `overlay.py` | 完成，已接入主循环 |
| 图表输出 | `plots.py` | 完成（未与 evaluate 端到端联调） |
| 采集工具 | `record.py` | 完成（未在真实摄像头验证） |
| R 键重选框 | `main.py` | 完成 |

`predictions.csv` 的 `control_value` 列每帧都有有限数值：KCF 为滑块位置 `[0, 1]`，CSRT 为圆半径 `[20, 90]`；STILL / UNKNOWN / LOST 时冻结不动。画面由 `overlay.draw_overlay` 画框与状态文字，再由 `widgets.draw_control` 叠加控件。

**尚未产生真实实验数据**，因此没有任何指标结论。动作判定的实际效果、阈值合理性、CSRT 在实拍远近素材上的尺度响应都未验证。

## 环境要求

- Windows 10/11 x64
- Python 3.11 及以上（本机实测 3.14.7）
- 依赖见 `requirements.txt`：OpenCV contrib 4.14.0.94、NumPy 2.5.4、matplotlib 3.11.2

**只能安装 `opencv-contrib-python`**。普通版 `opencv-python` 或 `opencv-python-headless` 缺少 KCF/CSRT，且混装会破坏导入。

## 安装

```powershell
python -m pip install --only-binary=:all: -r requirements.txt
python -m pip check
```

本机已配置 `.local/use-environment.ps1`（不入库），每个新终端先加载：

```powershell
. .\.local\use-environment.ps1
& $ProjectPython -m pip check
```

之后即可用 `& $ProjectPython` 替代下文所有 `python`。

## 快速验证（不需要摄像头）

```powershell
python scripts/check_environment.py
python -m unittest discover -s tests -v
```

第一条检查版本、分发包唯一性、KCF/CSRT 创建与单帧更新；第二条跑全部单元测试（当前 202 项，耗时依机器而异）。

只看编辑器与编码链路：

```powershell
python scripts/check_environment.py --codecs --plot
```

## 命令参考

所有脚本在本仓库根目录执行，`--help` 均可查看完整参数。

### 采集原始素材

```powershell
python record.py --student xuwenjie --camera 0 --raw-id XW_simple_01 `
    --condition simple --split tune --seconds 25
```

`condition` 取 `simple` / `clutter` / `challenge`，`split` 取 `tune` / `test`。写入 `data/<student>/raw/<raw_id>.avi`（MJPG、640×480、30 fps），并向 `data/<student>/manifest.csv` 追加一行。已存在的同名文件不会被覆盖。

### 清洗

先写人工计划 CSV（字段 `raw_id,clean_id,start_s,end_s,operation,reason`），再执行：

```powershell
python prepare_data.py --student xuwenjie --plan data/xuwenjie/cleaning_plan.csv
```

处理结果进 `data/<student>/clean/`，实际执行记录追加到 `cleaning_log.csv`。原始素材只读。

### 跑一次跟踪

```powershell
python main.py --task csrt --student xuwenjie `
    --video data/xuwenjie/clean/XW_simple_01_c01.mp4 `
    --roi 20 180 120 120 --variant improved --out results/xuwenjie/demo01
```

`--roi` 使用**缩放后**的坐标；省略则弹出交互窗口手动框选。输出目录必须不存在或为空。

输出文件：

| 文件 | 内容 |
|---|---|
| `predictions.csv` | 逐帧状态、特征、坐标、耗时（12 列） |
| `events.csv` | R 重选与退出事件，无事件时仅保留表头 |
| `run.json` | 生效配置、版本、ROI、完成状态；当前 `output_profile` 为 `interactive_control` |
| `annotated.mp4` | 带跟踪框、状态文字与虚拟控件的录像 |

画面的 `ALG FPS` 为当前帧 tracker＋motion＋control 的处理速率（1000 / processing_ms），不包含绘制、I/O 和播放等待，也不是输入视频帧率；首帧和零耗时帧不显示该值。评估汇总仍使用 1000 / mean(processing_ms)。

### 评估

```powershell
python evaluate.py --run results/xuwenjie/demo01 --labels data/xuwenjie/annotations/XW_simple_01.csv
```

`--aggregate` 汇总整批，`--audit` 复核成对运行。评估拒绝不完整运行、缺帧、标签重叠，不会静默丢帧。

### 出图

`evaluate.py --run` 会在运行目录写入 `summary.json`，其中包含混淆矩阵。据此出图：

```python
import json
from plots import save_confusion, save_feature_curve

with open("results/xuwenjie/demo01/summary.json", encoding="utf-8") as stream:
    summary = json.load(stream)

confusion = summary["confusion"]
save_confusion(confusion["matrix"], confusion["true_labels"],
               confusion["pred_labels"], "results/xuwenjie/demo01/confusion.png",
               task="csrt")
```

特征曲线需要逐帧的 `timestamps` 与 `features`，从 `predictions.csv` 读取后传入：

```python
import csv
from plots import save_feature_curve

with open("results/xuwenjie/demo01/predictions.csv", encoding="utf-8-sig", newline="") as stream:
    rows = list(csv.DictReader(stream))

save_feature_curve([float(r["timestamp_s"]) for r in rows],
                   [float(r["feature"]) if r["feature"] else None for r in rows],
                   0.08, "results/xuwenjie/demo01/feature_curve.png", task="csrt")
```

`plots.py` 只画传入的数据，不重算分母；缺失的 feature 会让曲线断开而不是插值为 0。

## 数据流程

```
摄像头 → record.py → data/<student>/raw/*.avi + manifest.csv
                         ↓ prepare_data.py（按人工计划裁剪）
                   data/<student>/clean/*.mp4 + cleaning_log.csv
                         ↓ main.py
                   results/<student>/<run>/{predictions,events}.csv + run.json
                         ↓ evaluate.py --run / --aggregate
                   summary.json / aggregate.json
                         ↓ plots.py
                   confusion.png / feature_curve.png
```

## 目录结构

```
main.py            跟踪入口
tracking.py        跟踪器创建与 ROI 校验
motion.py          特征、时间窗口、EMA、状态确认
video_io.py        输入读取、时间戳、缩放、写出
result_io.py       CSV / JSON / 事件写入与校验
widgets.py         虚拟滑块与圆（已接入主循环）
overlay.py         框、状态文字、性能叠加（已接入主循环）
plots.py           混淆矩阵与特征曲线
record.py          摄像头采集
prepare_data.py    按人工计划清洗
evaluate.py        指标计算与批次汇总
scripts/           环境自检
tests/             单元测试
config/            kcf.json、csrt.json
data/              个人素材（不入库）
results/           运行结果（不入库）
docs/              roadmap、进度、验收、环境、采集指南、报告模板
```

## 测试

```powershell
python -m unittest discover -s tests -v
```

测试只用合成素材与合成画面，**不代表真实手部效果**。

## 已知限制

1. **本机摄像头不可用**，属硬件层面问题（设备未枚举到 USB 总线），因此 `record.py` 与 `main.py --camera` 在本机无法完成真实采集验证。
2. **无真实手部短片**。动作判定的实际效果、阈值合理性、CSRT 在实拍远近素材上的尺度响应均未验证；合成素材上 CSRT 无法可靠触发 APPROACH（目标无纹理时尺度估计失效），所以 CSRT 控件的"跟随增长"只在单元测试层面验证过。
3. R 键重选框的交互流程只在模拟按键下测试过，未在真实窗口手工操作验证。
4. 所有指标结论都不存在——尚未产生任何正式实验数据。

## 分工

| 成员 | 主责 |
|---|---|
| 李磊（`lilei`） | 框架、配置、`main.py`、`tracking.py`、`motion.py`、`video_io.py`、`result_io.py`、`prepare_data.py`、`evaluate.py`、核心测试 |
| 徐文杰（`xuwenjie`） | `widgets.py`、`overlay.py`、`plots.py`、`record.py`、`scripts/check_environment.py`、README 与采集文档、CSRT 个人实验 |

详见 `AGENTS.md`、`docs/roadmap.md`、`docs/contributions.md`。
