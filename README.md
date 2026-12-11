# ResearchOS｜GitHub统一管理研究文件与进度

版本：2026-12-10 / V2。仓库：https://github.com/lyylyylyy1/ResearchOS 。已完成本机初始化，远端已核验为私有仓库。

## 正式文件

| 内容 | 正式来源 |
|---|---|
| 规则、一年及当前计划 | config/project.json、plans/ |
| 任务、实际用时、到期复习 | progress/tasks.csv、daily_log.csv、reviews.csv |
| 当前精选原件与可读副本 | materials/originals/、materials/readable/ |
| 资料身份与当前阅读位置 | materials/index.csv、state/current_reading.json |
| 公司池、证据与结论 | research/ |
| 接续摘要 | CHATGPT_CONTEXT.md（生成副本，不手改） |
| 本机路径 | config/local.json（不提交） |

GitHub是统一远端入口；本地克隆是Codex的工作目录。新增资料只导入当前需要研究的文件；大型或不适合入库的材料可留本地例外目录并记录索引。原件不适合入库时，不把一个本地路径误称为ChatGPT可访问内容。

## 共同阅读与回写

Codex读取原件，按需要生成保留页码、来源和原件哈希的Markdown或CSV，核对后提交并推送。标准ChatGPT GitHub应用按需读取；PDF/Excel能存进仓库不保证应用能直接解析其全部内容。图表与关键数据回原件核验，必要时在对话提供相应原页。

ChatGPT读取最新计划、阅读位置和可读资料，负责讲解与研究评审；学习结束整理真实反馈，由Codex写入正式台账并推送。双方聊天不自动合并，标准GitHub读取连接也不自动写入。连接未验证时用用户明确上传的原件及摘要接续。

## 两个命令

在仓库根目录执行；本机可能使用python3或py -3：

~~~bash
python scripts/researchos.py validate
python scripts/researchos.py export-context
~~~

脚本检查记录并导出摘要，不联网、不提交、不推送、不自动判定完成，也不负责PDF/Excel转换。

## 日常顺序

1. 开始时读取AGENTS、当前计划、真实台账和当前阅读记录；核对Git状态后同步，保护未提交修改。
2. 根据可用时长布置任务；确认正在阅读的文件版本和页码。
3. 用户反馈完成情况、实际用时与闭卷表现；Codex记录证据后更新。
4. 校验、导出、检查差异、提交并按授权推送，报告真实版本。
5. ChatGPT下一次按需重读最新记录；读不到时明确版本未知。

已有部署升级时，只导入缺失文件并合并schema，保护实际进度。历史旧计划在archive/initial_plans/20261210，不与当前计划并行执行。迁移区别见docs/migration_notes.md；每日任务接续见docs/automation_status.md。

年度与季度、12个月路线见 plans/master_plan.md；逐日队列见 plans/current_week.md；三类台账见 research/coverage/。
