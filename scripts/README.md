# ResearchOS 本地校验与上下文导出

依赖 Python 3.9 或更新版本的标准库，无需安装第三方包，也不访问网络。`git` 可选：不存在、尚未克隆或尚无提交时，仍可校验和导出。

在 ResearchOS 根目录执行：

```bash
python scripts/researchos.py validate
python scripts/researchos.py export-context
```

若系统的 Python 命令是 `python3`，把上面的 `python` 换成 `python3`。显式日期可用于核验某个已知时点，例如：

```bash
python scripts/researchos.py validate --as-of 2026-12-10
python scripts/researchos.py export-context --as-of 2026-12-10
```

默认日期是北京时间当天。`--as-of` 只决定资格、到期复习及滚动七日记录的查看时点，不会改变任何学习状态。不要为了让过期券池通过检查而故意使用旧日期。

也可从其他目录执行。`--root` 必须放在子命令前：

```bash
python /path/to/ResearchOS/scripts/researchos.py --root /path/to/ResearchOS validate
```

## 两个命令分别做什么

| 命令 | 读取 | 写入 |
|---|---|---|
| `validate` | 本页列出的源文件；仅校验结构和内部一致性 | 无 |
| `export-context` | 同上，另读取本仓库 Git 提交和工作区状态（若有） | 仅根目录 `CHATGPT_CONTEXT.md` |

出现结构错误时返回退出码 1，并停止导出。警告仍允许导出，例如用户只报告总用时、公告状态不是核验当天、尚未确定复习日期。工具不会提交 Git、推送、连接云盘、下载公告、标记任务完成或生成复习日期。

输出快照包含完整月度总计划、当前周计划、未完成任务、最近 14 项有证据的已完成任务及最后实际完成日、复习与基线诊断、公司候选池、滚动七日的**已记录**用时、导出时间、当前阅读对象和真实位置、Git 状态及各源文件的 SHA-256。末尾附原始资料索引全文，单独收到快照的 ChatGPT 也可找到资料编号对应的 URL。没有完成记录时明确写“尚无完成确认”；没有实际日志时显示“已记录 0”，并明确记录不足，两者都不能当作实际没学习。Git 信息是导出前状态，本次导出尚未包含在旧提交中；只有 Git 根目录与本 ResearchOS 根目录相同才引用该提交，不使用父目录仓库信息。

## 源文件与字段

所有 JSON、Markdown、CSV 使用 UTF-8；CSV 兼容 UTF-8 BOM。字段有逗号、引号或换行时须使用正确的 CSV 引号。额外列会保留在原文件，但不会自动展示在快照里。

| 文件 | 必需内容 |
|---|---|
| `config/project.json` | `schema_version: 1`、`timezone: "Asia/Shanghai"`、`start_date`、`end_date`。目标字段为 `average_daily_hours: 6`、`weekly_hours: 42`、`theory_fraction: 0.5`；`review_offsets_days` 为递增去重的正整数数组。 |
| `plans/master_plan.md` | 总计划原文，包括 12 个月规划。 |
| `plans/current_week.md` | 当前周安排原文，计划与实际完成需明确区分。 |
| `progress/tasks.csv` | `task_id,title,status,planned_date,completed_date,evidence_ref`；可选 `theory_minutes,practice_minutes,notes`。 |
| `progress/reviews.csv` | `review_id,question,status,learned_date,last_review_date,mastery_level,due_date,evidence_ref`；可选 `notes`。 |
| `progress/daily_log.csv` | `session_id,date,start_time,end_time,category,minutes,task_ids,evidence_ref,notes`。 |
| `research/universe.csv` | `company_id,company_name,industry,bond_code,maturity_date,bond_status,eligibility_as_of,eligibility_status,source_ref,notes`。 |
| `state/workspace.json` | JSON 对象；建议 `integration_status,repo_url,local_repo_path,external_materials_root`。未知值用 `null`；不得把计划部署写成已部署。 |
| `docs/source_index.md` | 原始资料索引原文，包括资料编号、URL 与资料状态；全文纳入快照。 |
| `state/current_reading.json` | `schema_version: 1`、当前文档信息、`position` 对象、`position_evidence_ref`、`open_questions`。未知值保留 `null`；完整记录纳入快照。 |

日期统一 `YYYY-MM-DD`。不知道的真实日期与数值留空，不能填估计值冒充事实。

### 任务与复习

- 任务状态：`planned`、`in_progress`、`completed`、`blocked`、`superseded`、`unconfirmed`。只有 `completed` 才能填实际完成日，且必须同时提供成果或用户反馈的 `evidence_ref`。
- 复习状态：`candidate`、`active`、`paused`、`baseline_needed`。`candidate` 不得填写学习日、掌握度、测试日或到期日；`baseline_needed` 不生成到期日。
- 有到期日必须已有实际学习日。任何实际学习记录须有证据引用，掌握度只允许 `0`—`4` 或空值。默认复习间隔仅是建议，工具不会自行推进间隔。
- `evidence_ref` 可写已存在的成果相对路径、带日期的真实用户反馈位置或可核验的记录 ID。校验只检查其存在于字段中，不证明引用内容真实或已掌握；需由使用者核对。

### 时间记录与重复计时

每行记录一次实际学习时段，`session_id` 唯一。`category` 只选 `theory` 或 `practice`；复习按实际活动性质归入其中一类。同一活动不得在两个类别重复计时。

有具体起止时间时，用 `HH:MM`，起点 `00:00`—`23:59`，终点也可用 `24:00`。分钟数必须等于结束减开始；包含休息或跨午夜时拆分记录。工具检查同一天全部带时间段记录是否重叠。

如果用户只反馈“今天理论 90 分钟”，保留 `start_time` 和 `end_time` 为空，`minutes=90`，在 `notes` 写明 `self_report_total`，并提供真实反馈的引用。工具会提示无法校验时段重叠。后续获得时间段后应更新原行，不再重复新增同一段学习。

滚动七日汇总**仅使用 daily_log**。tasks 中的理论/实践分钟是计划预算，不计入实际用时。缺失日志代表没有记录；周目标 42 小时和理论实践各半不会变成“欠下工时”。

### 当前原件与阅读位置

`state/current_reading.json` 保存当前文档标识、原件路径/URL、原件 SHA-256、可读副本路径、真实阅读位置及未解决问题。PDF 页序与印刷页码分开：`position.pdf_page` 是从 1 开始的正整数，`printed_page_label` 可保留原页码文字，`section` 记录章节。

未知位置用 `null`。填写页码或章节时，必须同时提供真实用户反馈或可核验记录的 `position_evidence_ref`；计划下一次要读的位置写 `next_step`，不能作为实际已读位置。看到哪一页不代表理解或掌握，后者仍以测试及复习台账为准。

`original_sha256` 若填写必须为 64 位十六进制。工具只检查格式，不会下载、转换或核对材料字节。使用者须确认 `materials/index.csv`、原件、可读副本的来源哈希一致；原件更新后，旧副本必须重新生成或明确标为旧版。摘要包含当前阅读记录，但不会拼入索引中的全部材料；ChatGPT 需要另按仓库路径读取对应资料。

### 公司与转债资格

`eligibility_status` 只能是 `eligible`、`excluded_short_maturity`、`company_only`、`needs_verification`。`bond_status` 只能是 `unknown`、`active`、`redeemed`、`delisted`、`excluded`。

`eligible` 必须有具体债券代码、法定到期日、资格核验日期、来源，且状态为 `active`。当前资格由 research/coverage/bonds.csv 维护，法定到期日须严格晚于研究日一周年；闰日周年按非闰年 2 月 28 日处理。research/universe.csv 只保留历史教学快照；公司研究仍可继续。

工具不会根据到期日判断债券是否真实存续，也不会核验是否已公告提前赎回。只有最新公告和证券资料足够时，才能把 `needs_verification` 改为 `eligible`。

## 与另一个 AI 交接

1. 先由使用者确认真实反馈、资料及状态，再修改源文件。
2. 运行 `validate`，处理错误，审阅警告。
3. 运行 `export-context`，审阅快照和 Git 差异。
4. 在已经核验身份与权限的私有仓库提交。需要另一个应用阅读时，提供最新快照，或让其实际读取该仓库对应提交。

上传快照不会使两个应用自动共享记忆；文件版本变化后需重新导出并交接。

## 有限行为验证

测试只使用临时目录，不改实际台账：

```bash
python -m unittest discover -s tests -p 'test_researchos.py'
```

覆盖无证据假完成、未学习却生成复习、重复计时、只报告总用时、日历年期限边界、快照导出不改变源文件、真实完成记录交接、不引用父目录 Git 仓库，以及当前阅读位置的证据约束和独立导出。
