# 开发身份与实际贡献记录

## 工作线归属说明（2026-11-16）

本仓库由李磊（`lilei`）与徐文杰（`xuwenjie`）共同完成。自 2026-11-16 起，本工作线由 **徐文杰** 操作；此前按仓库既有约定沿用"李磊"署名，现按实际操作者记录。

模块主责不因操作者变化而改变：

- 李磊主责：整体框架、环境与配置、`main.py`、`tracking.py`、`motion.py`、`video_io.py`、`result_io.py`、`prepare_data.py`、`evaluate.py`、两种任务配置、核心测试。
- 徐文杰主责：`widgets.py`、`overlay.py`、`plots.py`、`record.py`、`scripts/check_environment.py`、`tests/test_widgets.py`、README、采集指南及模板，以及 CSRT 个人数据采集、调参、正式实验与报告。
- 对李磊主责模块的补齐一律记为"协作完善"，不主张主责；对上游 `e097e69`/`234685f` 已有实现的原创权同样不主张。
- 更早的历史条目保留原文字，不改写他人记录。

## 当前工作线

- 开发人员：徐文杰（xuwenjie），本工作线自 2026-11-16 起由其操作。
- 执行范围：roadmap 的 `[P:徐文杰]` 任务及徐文杰个人实验；对李磊主责框架模块只做协作性补齐，记为协作完善。
- AI 辅助：Codex；逐次记录实际参与内容，不等同于本人独立编写或人工验收。
- 李磊的组件和个人实验保持原有责任归属，本工作线只记录依赖、接口与联调结果。
- 每次代码提交的标题、正文和交付说明按 AGENTS.md 标明实际开发人员；Git 身份使用真实配置，不冒用对方身份。

## 已发生的工作

| 阶段 | 开发人员/任务发起人 | 实际工作与 AI 辅助 | 人工验收状态 | Git 提交 |
|---|---|---|---|---|
| 2026-11-14 环境准备 | 李磊（用户随后明确身份） | 用户提出环境准备请求；Codex 阅读资料、扫描并安装依赖、配置 IDE、实现环境检查脚本、执行软件及桌面检查、编写环境/进度记录与 AGENTS.md | 未记录李磊亲自复验；证据为工具实际执行结果 | 未提交；目录尚无 .git |
| 2026-11-14 身份约定 | 李磊 | 用户明确只承担李磊部分并要求提交注明身份；Codex 更新 AGENTS.md、进度记录并建立本记录 | 用户身份和要求已明确；未新增业务功能 | 未提交 |
| 2026-11-14 M0.1 / M0.3 | 李磊（lilei） | 用户授权暂无数据集条件下完成本人 M0；Codex 新建两份任务默认 JSON、补充视频忽略规则、初始化本地 Git main、复验依赖/API/编码/绘图/摄像头、核对配置及忽略规则、更新进度/环境/贡献和 AGENTS 中仓库现状；保留原环境脚本及既有 GUI/ROI 证据 | 自动检查通过；证据为 .local/environment-m0-recheck.json、.local/m0-foundation-check.json 及先前原生 GUI 报告；李磊本人阅读/验收未记录，徐文杰解释器信息待提供 | 未提交、未暂存、未关联远端；未配置或伪造作者身份 |

`scripts/check_environment.py` 的 roadmap 主责仍为徐文杰；该文件是身份范围明确前，为用户已授权的环境准备实际生成的工具。保留此事实，不算作徐文杰本人已开发或验收，也不更改规划归属。

**两条历史线的归属差异（2026-11-16 核实）**：本地 `main` 中该文件由 `c4eaa4f`（署名 `[徐文杰]`）引入；而上游 `Miusdy/HTTSIC` 的 `234685f` 历史中，同一文件挂在 `eb4c40f`（署名 `[李磊]`）之下。两条线无共同祖先，属各自独立的提交历史。**上游把徐文杰主责文件并入 `[李磊]` 署名提交，不改变该文件的主责归属**：`scripts/check_environment.py` 的规划主责与成果归属仍为徐文杰，本工作线只保留"曾由 AI 在身份明确前生成"这一事实，不据此主张开发权，也不追溯改写任何历史作者。

## M0 首次提交与发布准备（2026-11-14）

开发人员：李磊（lilei）。用户在完成 M0 后明确授权提交并推送到 Miusdy/HTTSIC。此前表格的“未提交”记录对应当时状态。本次首次提交包含既有环境准备文件与 M0 默认配置，保留两份规划文档当前位于 docs/ 的目录调整；未将既有环境脚本重新记为李磊或徐文杰独立编写。

Codex 辅助：检查私有目标仓库与权限、核对已连接 GitHub 账号的邮箱，仅配置仓库级 Git 身份、关联 origin、修正 AGENTS 文档路径、整理提交、执行验证与推送。提交前再次运行 pip check、环境默认 API 检查并核对配置、暂存文件与忽略规则；没有新增业务测试或学生本人验收。当前提交标识可由 `git log --format=fuller -- docs/contributions.md` 查证，不预填哈希；远端发布成功与否以实际推送结果为准。

## M1 最小跟踪闭环（2026-11-16）

开发人员：李磊（lilei）。用户授权继续 M1 中李磊的任务，并确认暂时没有短片；用户另提供徐文杰摄像头不可用、暂未调整的外部情况。

- 任务/模块：M1.1、M1.3；M1.2 的框记录准备。新增 main.py、tracking.py、video_io.py、tests/test_pipeline.py；维护进度、环境、验收及本贡献记录。两个 tracker 的框架接入均属李磊，不算徐文杰个人 CSRT 成果。
- 实际实现：互斥输入 CLI、ROI、逐帧 tracker、保留比例的缩放、视频/摄像头时钟、最小框显示、Q/取消/异常释放、原始框 CSV、视频写出与逐帧读回；正式动作判断和 M3 输出未实现。
- AI 辅助：Codex 阅读资料与已有状态，设计并编写上述代码和 15 项 unittest，执行环境复验、自动测试和原生 GUI 操作，整理证据与文档；没有启动多代理，未修改徐文杰主责组件。
- 验证：`-m unittest discover -s tests -v` 共 15 项通过（.local/m1-20261116/unittest.txt）；`main.py --help` 正常；两种 tracker 的 synthetic EOF 闭环和两类编码通过；原生 ROI 确认/取消、KCF/CSRT 的 Q 提前退出及视频读回已记录。详见 docs/acceptance.md。
- 人工验收：未记录李磊本人阅读/实测。无真实短片，因此 M1.2 为 BLOCKED_EXTERNAL；没有手部定位准确率、真实 CSRT 尺度变化或课程实验结论。
- Git：M0 基线 eb4c40f；开发完成时为工作区修改，用户随后授权复核并提交。提交前检查仓库级姓名和邮箱与 M0 已核验身份一致，未更改身份或全局配置；本次本地提交可由 `git log --format=fuller -- main.py` 查证，未推送远端。

提交复核：Codex 对照 M1 范围逐项阅读实现及测试，重新执行 pip check、默认环境检查、`main.py --help` 和 15 项 unittest，全部通过；日志另存 `.local/m1-precommit-environment-20261116.json`、`.local/m1-precommit-tests-20261116.txt`，没有覆盖开发阶段证据。本次额外 AI 辅助为代码复核、提交范围与忽略规则检查、记录更新和 Git 提交；未将用户授权提交记作用户已亲自完成实拍验收。

## M2.1 动作核心与完整配置（2026-11-16）

开发人员：李磊（lilei）。用户明确授权本轮完成 M2.1；未扩展到 M3 或徐文杰主责组件。

- 任务/模块：新增 motion.py、tests/test_motion.py；main.py 完整配置加载与校验，原 pipeline 测试同步调用更名后的 load_config；更新进度、环境、验收和贡献记录。两份配置默认值不变。
- 实际实现：两种任务的 EMA、滑动时间窗口、候选持续确认、UNKNOWN/LOST/reset；完整 12 字段校验及共同预热约束。动作尚未接入主循环，R/控件与完整结果输出待后续任务。
- AI 辅助：Codex 阅读规划与当前代码，设计、编写和复核实现及 18 项新增测试，执行环境复核、33 项测试与 CLI 帮助检查，整理证据和文档。未启动多代理，未改动 X 主责组件。
- 验证：`-m unittest discover -s tests -v` 共 33 项通过（新增 18＋既有 15）；pip check、默认环境 API、main.py --help 成功。原始日志在 `.local/m21-20261116-114226/`，详见 docs/acceptance.md。
- 人工验收：尚未记录李磊本人阅读或实拍验收。新增测试全部为 synthetic 数值序列；原闭环测试为 synthetic 视频，没有个人课程数据、实验指标或徐文杰个人 CSRT 成果。
- Git：开发基线 e097e69；开发结束时未提交。用户随后授权验证完备性并提交本地 Git，仓库级姓名/邮箱及实际作者身份与既有已核验李磊身份一致；未变更身份配置或推送远端。本次提交可由 `git log --format=fuller -- motion.py` 查证。

提交复核追加记录：Codex 按 M2.1 契约审查实现与测试，新增默认十进制阈值边界回归，实际复现 3 个子用例失败并修复舍入误判；测试总数为 34（动作/配置 19＋既有 15），全部通过。重新执行 pip check、默认环境检查及 --help，证据另存 `.local/m21-precommit-20261116-114547/`。额外 AI 辅助包括边界问题修复、验证、文档和提交范围检查及本地 Git 提交；没有将用户授权记为本人已实拍验收。

## M1 结果契约补全（2026-11-16，协作完善，非主责）

**归属澄清（重要）**：上游 `Miusdy/HTTSIC` 的 `e097e69`（M1）与 `234685f`（M2.1）两条提交署名 `[李磊]`，属李磊主责实现。本轮工作是在这两条已有实现之上做协作性完善（补缺、对齐 roadmap 契约），**不据此对 `main.py`、`motion.py`、`tracking.py`、`video_io.py` 的原创实现主张主责**，也不把 M3.1–M3.3、M2.3 记为主责完成的里程碑。

开发人员：徐文杰（xuwenjie）。用户判定上游 M1 不完善，授权在本地补全上游。以上游 `234685f` 为基线，未覆盖其 motion/tracking/video_io 实现。

- 任务/模块：**协作完善**（非主责）。新增 result_io.py、synthetic.py、tests/test_results.py；扩展 main.py 以补齐 roadmap 4.5 的结果契约。这些均为 roadmap 中李磊主责的框架模块，本项只做补齐，主责归属不变。
- 本人主责范围：`widgets.py`、`overlay.py`、`plots.py`、`record.py`、`scripts/check_environment.py`、`tests/test_widgets.py`、README、采集指南及模板，以及 CSRT 个人数据与正式实验，本项尚未开始；`control_value` 列按此边界留空。
- 实际改动：predictions.csv／events.csv／run.json 三份 roadmap 4.5 契约产物；MotionJudge 接入主循环（首帧播种 UNKNOWN、无效框 reset→LOST）；`--variant baseline|improved`（baseline 仅覆盖 ema_alpha、confirm_s）；R 重选框与 reset/reset_cancelled 事件；`--eval` 由拒绝改为限定 video 与 student→task 配对。annotated 视频按 roadmap 4.5 命名，替换上游 M1 的 tracked。
- AI 辅助：Codex 逐文件比对上游与本地两套实现，判定差异性质后确定“补缺而非覆盖”策略，编写三个模块与 16 项测试，执行全量回归与端到端实跑，整理文档。未启动多代理。
- 验证：全量 50 项 unittest 通过（上游 34 项原样保留 + 新增 16 项）。端到端跑 30 帧合成短片，KCF 得 22 RIGHT／2 STILL／6 UNKNOWN，CSRT 得 9 APPROACH／15 STILL／6 UNKNOWN，与两跟踪器的动作语义设计一致。三处上游测试断言随契约调整：annotated 命名、--eval 语义、无效框不落坐标（此项按上游语义修正了本地实现）。
- 人工验收：未记录本人阅读。全部素材为 synthetic，无个人课程数据、无手部效果结论、无指标统计。
- Git：基线 234685f，分支 codex/m1-complete-results，本轮提交后可由 `git log --format=fuller -- result_io.py` 查证。该提交的性质是协作完善，不改写上游历史作者，不追溯声称上游实现由本人完成。

## 后续记录要求

每次代码提交追加真实条目，包含开发人员、roadmap 任务 ID、文件/功能、AI 实际参与、执行过的验证、待人工验收项，以及提交后可查证的 commit 标识。不要预填不存在的提交哈希、实验结果或个人贡献。
