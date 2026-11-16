"""合成素材生成器。

仅用于软件验证：在缺少实拍短片时，让 ``--no-display`` 路径跑通读帧、跟踪、
CSV 与视频写出读回。**不是手部数据**，不证明算法有效，不能作为课程实验素材。
写出的每一帧都带 ``synthetic`` 角标，文件名也必须含该词。
"""

from pathlib import Path

import cv2
import numpy as np


TAG = "synthetic"

WIDTH = 320
HEIGHT = 240
FPS = 20.0
COUNT = 30

# 后半程目标逐渐放大，用于观察 CSRT 的面积/尺度曲线。
_GROW_START_SIDE = 60
_GROW_END_SIDE = 100


def _background(width, height):
    frame = np.full((height, width, 3), 40, dtype=np.uint8)
    # 静态网格便于目视确认画面在动，也避免被跟踪器当成目标纹理。
    for x in range(0, width, 40):
        cv2.line(frame, (x, 0), (x, height), (70, 70, 70), 1)
    for y in range(0, height, 40):
        cv2.line(frame, (0, y), (width, y), (70, 70, 70), 1)
    return frame


def object_size(index, count):
    half = count // 2
    if index < half:
        return _GROW_START_SIDE, _GROW_START_SIDE
    grow = (index - half) / max(1, count - 1 - half)
    side = int(round(_GROW_START_SIDE + (_GROW_END_SIDE - _GROW_START_SIDE) * grow))
    return side, side


def object_origin(index, count, width, height, side):
    span = max(1, width - side - 20)
    x = 10 + int(round(span * index / max(1, count - 1)))
    y = (height - side) // 2
    return x, y


def frames(count=COUNT, width=WIDTH, height=HEIGHT):
    result = []
    for index in range(count):
        frame = _background(width, height)
        side, _ = object_size(index, count)
        x, y = object_origin(index, count, width, height, side)
        cv2.rectangle(frame, (x, y), (x + side, y + side), (200, 120, 60), -1)
        cv2.circle(frame, (x + side // 2, y + side // 2), max(2, side // 6),
                   (240, 240, 240), -1)
        cv2.putText(frame, f"{TAG} {index:03d}", (6, height - 8),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, (180, 180, 180), 1, cv2.LINE_AA)
        result.append(frame)
    return result


def initial_roi(count=COUNT, width=WIDTH, height=HEIGHT):
    """与第一帧目标位置一致的初始框 ``(x, y, w, h)``，坐标为源画面尺度。"""
    side, _ = object_size(0, count)
    x, y = object_origin(0, count, width, height, side)
    return (x, y, side, side)


def write(path, count=COUNT, width=WIDTH, height=HEIGHT, fps=FPS):
    """写出合成视频。文件名必须含 ``synthetic``，防止与实拍素材混淆。"""
    target = Path(path)
    if TAG not in target.stem.lower():
        raise ValueError(f"Synthetic video name must contain {TAG!r}: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    writer = cv2.VideoWriter(str(target), cv2.VideoWriter_fourcc(*"mp4v"),
                             fps, (width, height))
    if not writer.isOpened():
        writer.release()
        raise RuntimeError(f"Cannot open writer for synthetic video: {target}")
    try:
        for frame in frames(count, width, height):
            writer.write(frame)
    finally:
        writer.release()
    return target
