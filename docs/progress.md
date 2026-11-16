# 开发进度

更新：2026-11-16（Asia/Shanghai）。开发人员：李磊（lilei）。本轮按用户“接着做 M1 李磊需要做的内容”授权，完成 M1.1、M1.3 的软件实现和本机验证；用户明确暂时没有短片，M1.2 保持 BLOCKED_EXTERNAL。徐文杰摄像头设备不可用、暂未调整，不阻塞本机 M1 开发。AI 实际辅助见 docs/contributions.md。

下表保留全项目进度便于交接，不表示本工作线负责全部任务。当前执行范围为 `[L]`、`[P:李磊]` 和联合任务中的李磊部分；徐文杰组件作为协作依赖跟踪。

| ID | 状态 | 主责 | 实际产物 | 验证命令/证据 | 待解决问题 |
|---|---|---|---|---|---|
| ENV-LOCAL | DONE | AI 辅助准备，人员待验收 | 依赖、IDE 配置、环境报告 | docs/environment.md；.local/environment-final.json；pip check | 本机基础环境就绪，不能替代业务验收 |
| AGENTS | DONE | AI 辅助整理，人员待审核 | 根目录 AGENTS.md | 根据两份文档与本地实测构建 | 后续按实际实现维护 |
| M0.1 | DONE | 李磊 | 检查现有指令/文件；本地 Git main；.gitignore；进度记录；config/kcf.json、config/csrt.json | .local/m0-foundation-check.json：两份配置各 12 项与 roadmap 4.3 一致；11 个忽略路径、6 个应保留路径检查通过；git status 检查 | 用户已授权提交/推送；配置加载属于 M2.1 |
| M0.2 | DONE | 徐文杰（规划归属；身份明确前由 AI 实现） | scripts/check_environment.py | 默认 API、--help、编码/绘图、GUI/ROI、摄像头实测 | 保留既有成果；后续不由本工作线主动扩展，不表示本人已完成阅读验收 |
| M0.3 | DONE | 李磊 | 本机 Windows 验证、精确 requirements.txt、环境记录 | .local/environment-final.json 的 GUI/ROI 原生证据；本轮 .local/environment-m0-recheck.json 的双 tracker、摄像头、编码/绘图；pip check 通过 | DONE 仅指该任务的本机验证与锁定；学生本人阅读/人工验收尚未记录 |
| M0-PAIR | BLOCKED_EXTERNAL | 徐文杰提供本人信息；李磊汇总 | 李磊本机为 Miniconda base / CPython 3.14.10 x64；徐文杰解释器信息尚缺 | docs/environment.md；2026-11-16 用户说明徐文杰摄像头不可用、暂未调整 | 待本人解释器信息及设备恢复；第二台完整复验归 M6.2，不将本机证据代替第二台 |
| M1.1 | DONE | 李磊 | main.py、tracking.py、video_io.py：CLI、输入/缩放/时间戳、两种 tracker、ROI、框显示、Q/关闭退出、释放资源 | 15 项 unittest；原生 Windows ROI 确认/取消、KCF/CSRT 框显示与 Q 退出；docs/acceptance.md | 本轮摄像头业务路径为模拟测试，真实手部效果归 M1.2；M1 最小框绘制不接管 X 的 overlay |
| M1.2 | BLOCKED_EXTERNAL | 李磊 | raw_boxes.csv 已支持原始 x/y/w/h/area 时序记录 | 用户于 2026-11-16 明确暂时没有短片 | 待真实横移、远近短片；未验证手部跟随效果或 CSRT 真实尺度曲线，synthetic 不能替代 |
| M1.3 | DONE | 李磊 | --no-display、合成生成逻辑、tests/test_pipeline.py、CSV/视频读回验证 | 两种真实 tracker 各处理 12 帧，CSV/解码帧数一致；mp4v/MP4 和 MJPG/AVI、空格路径通过；.local/m1-20261116/unittest.txt | 仅软件验证，不产生课程实验或个人真值 |
| M2.1–M2.4 | TODO | 李磊/徐文杰 | — | — | 判断、控件及集成未开始 |
| M3.1–M3.3 | TODO | 李磊 | — | — | 结果保存未开始 |
| M4.1–M4.3 | TODO | 徐文杰/李磊/各自 | — | — | 采集清洗工具及个人数据未开始 |
| M5.1–M5.4 | TODO | 李磊/徐文杰/各自 | — | — | 评估、绘图、正式实验未开始 |
| M6.1–M6.4 | TODO | 李磊/徐文杰/各自 | — | — | 整体验收和交付未开始 |

M0 尚不整体标为 DONE，但李磊负责的 M0 开发与本机环境工作已完成。M0 当轮未创建业务测试；本轮 M1 新增 15 项测试，未创建课程数据、人工标注或实验指标。未修改 roadmap、原开发文档或徐文杰主责组件。M0 首次提交为 eb4c40f；用户随后授权复核并提交 M1，本次本地提交信息以 Git 历史为准，未推送远端。

配置说明：两份 JSON 仍保留 roadmap 4.3 的完整公共字段，初始值相同，由 CLI --task 选择。M1 仅加载并校验 resize_width/mirror/编码组合；动作参数校验与 baseline 覆盖留待后续，未进行实拍调参。

M1 输出为 raw_boxes.csv、tracked.mp4（或 .avi）和 m1_run.json，明确属于原始跟踪诊断；未生成 M3 的 predictions.csv/run.json/events.csv，也不能用于正式评估。画面 INIT/TRACKING/LOST 是 M1 诊断文字，不是动作分类；--eval 明确拒绝，R/动作历史/控件/完整 overlay 留在 M2。CSV 与视频保存是 M1 读写闭环所需的最小实现，不将 M3 标为完成。

下一可执行任务：另行推进 M2.1 的 MotionJudge 与完整配置校验；真实短片提供后补 M1.2。X 的 widgets/overlay 尚缺，固定接口以 roadmap 4.1 为准，后续 M2.3 联调需交接，不由本工作线代做。第二台设备问题只影响对应验收项。

提交前复核（2026-11-16）：对照 M1 任务和数据边界检查实现，未发现阻塞软件提交的问题；重新执行 pip check、环境默认 API 检查、15 项 unittest 和 --help，全部通过。证据另存 `.local/m1-precommit-environment-20261116.json` 与 `.local/m1-precommit-tests-20261116.txt`。保留先前原生 GUI 证据，未重做 GUI 或声称实拍验收完成。
