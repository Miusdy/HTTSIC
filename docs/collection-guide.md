# 数据采集指南

面向 `record.py`。所有素材为个人独立拍摄，两人不得共用原始文件。

## 一、采集量

每人 **12 段**，每段 20～30 秒，按下面的场景分配：

| 场景 | 段数 | 调参（tune） | 测试（test） |
|---|---|---|---|
| 简单背景 | 6 | 3 | 3 |
| 复杂背景 | 3 | 1 | 2 |
| 挑战场景 | 3 | 1 | 2 |
| **合计** | **12** | **5** | **7** |

- **简单背景**：白墙、纯色桌面，无其他移动物体。
- **复杂背景**：书架、显示器、有纹理的墙面。
- **挑战场景**：逆光、深色衣袖、手部进出画面边缘、部分遮挡。

## 二、拍摄要求

1. **固定机位**。整段录制期间摄像头不动，用支架或把笔记本放稳。
2. **开始时静止约 2 秒**，再开始做动作。这 2 秒用于历史播种与预热。
3. **单只手**，整段只用同一只手，保持在同一平面附近。
4. **KCF 段（横向任务）**：手掌在画面内左右平移，幅度约为画面宽度的 1/4～1/2，速度均匀。
5. **CSRT 段（远近任务）**：固定手型与朝向，手掌沿镜头光轴缓慢前后移动，不翻转、不侧向大幅移动。
6. 每段内三类动作都要出现：目标动作、反向动作、静止。不要整段只做一个方向。
7. 光线稳定，避免录制中途开关灯。

## 三、命名

`<姓名缩写>_<场景>_<序号>`，只用字母、数字、下划线、连字符：

```
XW_simple_01     XW_simple_06
XW_clutter_01    XW_challenge_01
```

`--condition` 与 `--split` 必须与你的采集计划一致，因为 `prepare_data.py` 会校验 manifest 中的这两个字段，且**同一个原始文件不允许同时出现在调参集与测试集**。

## 四、录制命令

```powershell
python record.py --student xuwenjie --camera 0 --raw-id XW_simple_01 `
    --condition simple --split tune --seconds 25
```

- 预览窗口显示 `REC 12.3s Q: stop`，按 Q 或 Esc 提前结束，**实际时长仍会如实记录**。
- 写入磁盘的是摄像头原始帧，预览上的红字不会进入录像。
- 目标文件已存在时立即退出，不会覆盖。要重录请先确认旧文件是否要保留。
- 全程不启动跟踪，采集与算法验证互不干扰。

录制结束后终端会打印帧数、媒体时长与实测采集率：

```
recorded 748 frames in 25.104 s
media duration 24.933 s at 30.000 fps (measured 29.796 fps)
path data/xuwenjie/raw/XW_simple_01.avi
```

## 五、质量检查

`manifest.csv` 里的 `measured_capture_fps` 与 `fps` 相差超过 15% 且录制时长 ≥1 秒时，`notes` 会自动写入：

```
time distortion (18% off requested fps); re-record
```

**出现这条标记必须重录。** 原因是 AVI 以固定 30 fps 播放，如果实际采集只有 24 fps，视频里的"秒"就不是真实物理时间，后续所有基于时间戳的分折都会失真。

其他检查项：

- [ ] 整段画面稳定，无自动曝光剧烈跳变
- [ ] 手部全程在画面内，未出框
- [ ] 起始 2 秒静止清晰可见
- [ ] 三类动作都有出现
- [ ] `notes` 中没有 time distortion 标记

## 六、manifest 字段

`data/<student>/manifest.csv` 由 `record.py` 自动追加，不需要手工编辑：

| 字段 | 含义 |
|---|---|
| `raw_id` | 唯一编号，对应文件名 |
| `owner` | 采集者（`lilei` / `xuwenjie`） |
| `path` | 相对仓库根的路径 |
| `captured_at` | UTC 采集时间 |
| `device` | 摄像头索引 |
| `width` / `height` | 分辨率 |
| `fps` | 写入文件的标称帧率 |
| `frame_count` | 实际帧数 |
| `duration_s` | 媒体时长（帧数 ÷ fps） |
| `capture_elapsed_s` | 墙钟实际耗时 |
| `measured_capture_fps` | 实测采集率 |
| `condition` / `split` | 场景与用途 |
| `notes` | 备注，含失真标记 |

`prepare_data.py` 会校验：`owner` 必需与 `--student` 一致、`condition` 与 `split` 取值合法、`path` 必须是仓库相对路径、同一路径不得对应多个 `raw_id`。

## 七、常见问题

**摄像头打不开**：先试 `--backend dshow`，再试 `--backend msmf`。仍失败则检查设备管理器是否枚举到摄像头；本仓库的开发机曾出现设备完全不在 USB 总线上（Fn 键关闭或排线问题），此时任何软件手段都无效。

**录制帧率偏低**：关闭其他占用摄像头的程序，降低环境光不足导致的自动降帧，或改用 `--no-preview` 减少渲染负担。

**误用了别人的素材**：立即删除对应 manifest 行与视频文件，重新采集。不得用同一份原始文件为两人生成结果。

**需要重录但不想丢旧文件**：先把 `data/<student>/raw/<raw_id>.avi` 改名归档，再用同一个 `raw_id` 重录；注意 manifest 中会出现两条同 `raw_id` 记录，需手工删掉旧的一条，否则 `prepare_data.py` 会报重复。
