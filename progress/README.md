# 进度与复习的填写规则

tasks.csv 的 theory_minutes / practice_minutes 只是计划预算。实际时间只填 daily_log.csv，汇总不能把两表相加。

| 表 | 一行代表 | 可以填入的事实 |
|---|---|---|
| tasks | 一个有验收标准的任务 | planned/in_progress/completed/blocked/superseded/unconfirmed；完成须有日期和证据 |
| daily_log | 一个已发生的时段，或一次按类别拆分的真实总时长反馈 | theory/practice；起止时间和分钟相符；证据可为保存的用户反馈 |
| reviews | 一个可闭卷回答的核心问题 | 实际学习日、最近测试日、0—4级表现、下一次复习日 |

用户只说“今天学了两小时”，不应猜测理论实践各一小时；先保留原反馈，分类未明确时暂不计入分类汇总。只报告总分钟但分类明确时，起止时间留空并写 self_report_total。重复转述同一反馈不能重复记账。

复习采用0不会、1需提示、2能解释、3能应用本公司、4能迁移并指出边界。candidate没有学习日、掌握度或到期日；有真实学习证据后才改 active。旧知识先用 baseline_needed。失败可在1—3天内再测；熟练则延后。每日复习30—45分钟通常已包含于学习预算。

证据引用建议为相对路径，例如 evidence/2026-12-11_feedback.md 或 research/companies/300567/brief_v1.md。用户自报与成果核验分别写清，脚本只能检查记录结构，不能证明研究结论正确。

可选topic列记录同一时段的主方向（semiconductor / nonferrous / convertible_bonds / quant / integration_review）；它与category理论/实践是两维标签，不能重复计时。tasks的topic_budget_hours同样只是计划，不算实际完成。
