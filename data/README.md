# data/ 目录说明

个人采集素材存放处。**整个目录不进 Git**（`.gitignore` 中 `data/*` 生效，仅保留本说明文件）。

## 目录结构

```
data/<student>/                  lilei 或 xuwenjie
  raw/<raw_id>.avi               原始素材，只读，不修改
  clean/<clean_id>.mp4           按清洗计划裁剪后的素材
  annotations/<raw_id>.csv       人工动作标注与抽查框
  manifest.csv                   由 record.py 自动追加
  cleaning_plan.csv              人工编写的裁剪计划
  cleaning_log.csv               由 prepare_data.py 实际执行后追加
```

## 为什么不入库

- 原始视频体积大，GitHub 不适合存放
- 素材属个人数据，不应进入共享仓库
- 视频文件已全局忽略（`*.mp4` / `*.avi` 等），即使放在别的目录也不会被误提交

## 与代码的关系

- `record.py` 写 `raw/` 与 `manifest.csv`
- `prepare_data.py` 读 `raw/` + `cleaning_plan.csv`，写 `clean/` + `cleaning_log.csv`
- `main.py` 读 `clean/`，写 `results/`
- `evaluate.py` 读 `results/` + `annotations/`

## 采集规范

见 `docs/collection-guide.md`：每人 12 段、场景分配、命名规则、质量检查项。

## 注意

manifest 中的 `path` 必须是**仓库相对路径**（如 `data/xuwenjie/raw/XW_simple_01.avi`），不能写入绝对路径。`prepare_data.py` 会拒绝绝对路径与跨目录引用。

不同人的素材不得混用。同一份原始文件不允许同时出现在调参集与测试集。
