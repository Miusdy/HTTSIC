# 开发进度

更新：2026-11-14（Asia/Shanghai）。开发人员：李磊（lilei）。按本次“暂无数据集，完成 M0 中本人任务”的授权，已完成 M0.1 和 M0.3 的本机工作；两人解释器信息齐备这一阶段条件仍待外部补充。AI 实际辅助见 docs/contributions.md。未启动 M1–M6 业务实现。

下表保留全项目进度便于交接，不表示本工作线负责全部任务。当前执行范围为 `[L]`、`[P:李磊]` 和联合任务中的李磊部分；徐文杰组件作为协作依赖跟踪。

| ID | 状态 | 主责 | 实际产物 | 验证命令/证据 | 待解决问题 |
|---|---|---|---|---|---|
| ENV-LOCAL | DONE | AI 辅助准备，人员待验收 | 依赖、IDE 配置、环境报告 | docs/environment.md；.local/environment-final.json；pip check | 本机基础环境就绪，不能替代业务验收 |
| AGENTS | DONE | AI 辅助整理，人员待审核 | 根目录 AGENTS.md | 根据两份文档与本地实测构建 | 后续按实际实现维护 |
| M0.1 | DONE | 李磊 | 检查现有指令/文件；本地 Git main；.gitignore；进度记录；config/kcf.json、config/csrt.json | .local/m0-foundation-check.json：两份配置各 12 项与 roadmap 4.3 一致；11 个忽略路径、6 个应保留路径检查通过；git status 检查 | 用户已授权提交/推送；配置加载属于 M2.1 |
| M0.2 | DONE | 徐文杰（规划归属；身份明确前由 AI 实现） | scripts/check_environment.py | 默认 API、--help、编码/绘图、GUI/ROI、摄像头实测 | 保留既有成果；后续不由本工作线主动扩展，不表示本人已完成阅读验收 |
| M0.3 | DONE | 李磊 | 本机 Windows 验证、精确 requirements.txt、环境记录 | .local/environment-final.json 的 GUI/ROI 原生证据；本轮 .local/environment-m0-recheck.json 的双 tracker、摄像头、编码/绘图；pip check 通过 | DONE 仅指该任务的本机验证与锁定；学生本人阅读/人工验收尚未记录 |
| M0-PAIR | BLOCKED_EXTERNAL | 徐文杰提供本人信息；李磊汇总 | 李磊本机为 Miniconda base / CPython 3.14.10 x64；徐文杰未提供 | docs/environment.md 的人员环境表 | M0 整体完成条件缺徐文杰准确解释器信息；第二台 Windows 完整复验还需在 M6.2 验收 |
| M1.1–M1.3 | TODO | 李磊 | — | — | 跟踪主程序和真实短片未开始 |
| M2.1–M2.4 | TODO | 李磊/徐文杰 | — | — | 判断、控件及集成未开始 |
| M3.1–M3.3 | TODO | 李磊 | — | — | 结果保存未开始 |
| M4.1–M4.3 | TODO | 徐文杰/李磊/各自 | — | — | 采集清洗工具及个人数据未开始 |
| M5.1–M5.4 | TODO | 李磊/徐文杰/各自 | — | — | 评估、绘图、正式实验未开始 |
| M6.1–M6.4 | TODO | 李磊/徐文杰/各自 | — | — | 整体验收和交付未开始 |

M0 尚不整体标为 DONE，但当前条件下李磊负责的 M0 开发与本机环境工作已完成。暂无数据集不阻塞这些任务。本轮未创建课程数据、标注、实验指标或业务测试，未运行空测试集并声称通过；synthetic 环境检查不证明手部算法效果。未修改 roadmap、原开发文档或徐文杰主责组件内容；保留用户将两份规划文档移到 docs/ 的目录调整。用户随后授权将当前 M0 基础文件首次提交并推送，实际提交以 Git 历史为准。

配置说明：两份 JSON 都保留 roadmap 4.3 的完整公共字段，初始值相同，任务由后续 CLI 的 --task 选择。它们是未调参的 improved 默认值；baseline 的两项运行时覆盖及参数校验在后续业务开发实现，M0 不生成独立基线文件或占位模块。

下一可执行任务（另行开展 M1 时）：实现 CLI、video_io、tracking 和两种 task 的 synthetic 闭环；M1.2 的真实手部短片另待采集。徐文杰负责的组件缺失时记录接口交接，不自行代做；第二台环境和真实数据只影响对应验收项。
