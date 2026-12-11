# ResearchOS项目工作约定

## 每次开始

读取config/project.json、plans/master_plan.md、plans/current_week.md、progress/tasks.csv、progress/reviews.csv、progress/daily_log.csv、research/universe.csv、state/workspace.json、materials/index.csv、state/current_reading.json。需要来源时读取research/source_register.csv和docs/source_index.md。只把实际读取过的版本称为已读取。

先查看Git分支、status和remote，保护已有未提交修改，再决定如何同步。不得强推或清空历史来绕过差异。升级本包只导入缺失文件、合并schema，不以初始表覆盖真实进度和阅读状态。

## 培养目标

执行 plans/master_plan.md 的一年三目标计划。每周半导体17小时、有色15小时、转债10小时，滚动周理论与实践各约21小时。
每周按实际存续及法定到期日严格晚于研究日一周年复核全市场。每月审计 research/coverage/ 三表；退出保留历史，待核实逐项列示。所有合格券逐券研究，发行人去重建基本面卡。所有重点公司逐家完成八模块、六项交付和独立答辩。

## 真实学习记录

已推送、计划日期已过、AI已生成文件，都不等于用户完成。completed须有真实日期和evidence_ref。用户自述可作为已自报完成的证据，但掌握度仍需测试，不把自述说成独立核验。

没有实际学习日期不生成复习日期。K000旧模具题只有历史3/3，需基线诊断。每周约8—12个核心问题，默认实际学习日后1、3、7、14、30、60、90日为初始复习窗口，随真实表现调整。

实际分钟只汇总daily_log；tasks中的分钟是计划预算。只报告分类总时长时不编造起止时间，notes写self_report_total；分类不明先保留原反馈，不能自行对半分。同一条反馈只入账一次，跨午夜按北京时间拆日。

## 文件与阅读

storage_mode为github_primary。精选原件在materials/originals，可读副本在materials/readable，关联记录在materials/index.csv；当前阅读位置在state/current_reading.json。research/source_register的repo_path和readable_path相对仓库根，original_sha256标识原件内容。路径留空表示尚未导入，不造链接。

导入仅针对用户提供或明确选定的当前资料。公开原始披露优先，卖方材料用于提出问题和交叉核验。大型或不适合入库的原件可留在本地例外目录，绝对路径只存被忽略的config/local.json（local_repo_path、可空的external_materials_root），不能将本地路径当作ChatGPT已获访问。

按需提取PDF页文本或Excel表格，保留原件；记录原件哈希、页序/印刷页码、转换来源和局限。扫描、图表、表格对齐、公式及关键数字需要时回原件核验。原件哈希改变后，旧副本标为待更新，不继续称同一版本。不以已提取文字冒称逐页看过原图。

区分披露日、报告期、价格时点、生效日；单位和合并口径明确。资料未取得标缺口，不编页码、行情、订单或财务数据。当前文件、已读位置、未理解问题和下次入口只依据真实反馈更新。

## 协作与结束

标准ChatGPT GitHub应用按需读取，不自动写入或监视文件。ChatGPT整理本次学习反馈，Codex作为正式档案主要写入端；一次由一个会话写台账。没有实际获授权的跨会话工具时，明确需要把反馈交给Codex，不能声称聊天自动同步。

只更新本次有证据的状态，必要时调整当前周计划和决策日志。运行validate和export-context，检查diff，再按既有授权提交和推送。报告完成、待做、阻塞、下次首项及真实提交/推送结果。

CHATGPT_CONTEXT是生成副本，不能双向编辑。快照中的Git提交是导出前基准，最终提交另报，不伪造自引用提交ID。导出成功不等于GitHub推送成功；本机读取成功不等于ChatGPT或每日任务已获仓库访问。
