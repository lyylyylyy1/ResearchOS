#!/usr/bin/env python3
"""Validate ResearchOS records or export an explicit ChatGPT handoff snapshot.

Standard library only. No network, state mutation, git commit, or git push.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

SHANGHAI = timezone(timedelta(hours=8), name="Asia/Shanghai")
SOURCES = (
    "config/project.json", "plans/master_plan.md", "plans/current_week.md", "plans/execution.md",
    "progress/tasks.csv", "progress/reviews.csv", "progress/daily_log.csv",
    "research/universe.csv", "state/workspace.json", "docs/source_index.md",
    "state/current_reading.json",
    "research/coverage/bonds.csv", "research/coverage/issuers.csv", "research/coverage/companies.csv",
)
CSV_FIELDS = {
    "research/coverage/bonds.csv": {'as_of', 'balance_yi', 'code', 'eligibility', 'evidence', 'issuer', 'maturity', 'name', 'source', 'status', 'stock_name', '估值比较', '信用偿付', '条款及事件', '结论与跟踪'},
    "research/coverage/issuers.csv": {'bonds', 'chain', 'eligibility', 'evidence', 'industry', 'issuer', 'status', 'stock_code', '三年及最新一期财务', '主业与同业', '债务与现金流', '条款与风险'},
    "research/coverage/companies.csv": {'chain', 'code', 'company', 'evidence', 'priority', 'annual_scope', 'delivery_month', 'reason', 'segment', 'source', 'status', '上下游', '交付及答辩索引', '产品技术资源', '定位', '竞争', '经营产能', '财务质量', '逻辑风险', '预测'},

    "progress/tasks.csv": {"task_id", "title", "status", "planned_date", "completed_date", "evidence_ref"},
    "progress/reviews.csv": {"review_id", "question", "status", "learned_date", "last_review_date", "mastery_level", "due_date", "evidence_ref"},
    "progress/daily_log.csv": {"session_id", "date", "start_time", "end_time", "category", "minutes", "task_ids", "evidence_ref", "notes"},
    "research/universe.csv": {"company_id", "company_name", "industry", "bond_code", "maturity_date", "bond_status", "eligibility_as_of", "eligibility_status", "source_ref", "notes"},
}
TASK_STATUSES = {"planned", "in_progress", "completed", "blocked", "superseded", "unconfirmed"}
REVIEW_STATUSES = {"candidate", "active", "paused", "baseline_needed"}
ELIGIBILITY_STATUSES = {"eligible", "excluded_short_maturity", "company_only", "needs_verification"}
BOND_STATUSES = {"unknown", "active", "redeemed", "delisted", "excluded"}
MISSING = {"", "—", "-", "null", "none", "未确认", "待填", "待核验", "不生成"}


def clean(value):
    value = str(value or "").strip()
    return "" if value.lower() in MISSING else value


def add_years(day, years):
    """Calendar-year anniversary; Feb 29 becomes Feb 28 in a non-leap year."""
    try:
        return day.replace(year=day.year + years)
    except ValueError:
        return day.replace(year=day.year + years, day=28)


class Records:
    def __init__(self, root, as_of):
        self.root = Path(root).resolve()
        self.as_of = as_of
        self.errors = []
        self.warnings = []
        self.texts = {}
        self.rows = {}
        self.hashes = {}
        self.project = {}
        self.workspace = {}
        self.current_reading = {}

    def error(self, label, text):
        self.errors.append(f"{label}: {text}")

    def day(self, value, label, required=False):
        value = clean(value)
        if not value:
            if required:
                self.error(label, "缺少日期")
            return None
        try:
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
                raise ValueError
            return date.fromisoformat(value)
        except ValueError:
            self.error(label, f"日期必须为有效的 YYYY-MM-DD，收到 {value!r}")
            return None

    def minutes(self, value, label, required=False, positive=False):
        value = clean(value)
        if not value:
            if required:
                self.error(label, "缺少分钟数")
            return None
        try:
            number = int(value)
            if str(number) != value or number < (1 if positive else 0):
                raise ValueError
            return number
        except ValueError:
            self.error(label, "分钟数必须为正整数" if positive else "分钟数必须为非负整数")
            return None

    def load(self):
        for rel in SOURCES:
            path = self.root / rel
            try:
                raw = path.read_bytes()
                text = raw.decode("utf-8-sig")
            except (OSError, UnicodeError) as exc:
                self.error(rel, f"无法读取 UTF-8 文件：{exc}")
                continue
            self.texts[rel] = text
            self.hashes[rel] = hashlib.sha256(raw).hexdigest()
            if rel.endswith(".json"):
                try:
                    value = json.loads(text)
                    if not isinstance(value, dict):
                        raise ValueError("顶层须为 JSON 对象")
                    if rel == "config/project.json":
                        self.project = value
                    elif rel == "state/workspace.json":
                        self.workspace = value
                    elif rel == "state/current_reading.json":
                        self.current_reading = value
                except (ValueError, TypeError) as exc:
                    self.error(rel, f"JSON 无效：{exc}")
            elif rel in CSV_FIELDS:
                reader = csv.DictReader(io.StringIO(text))
                fields = reader.fieldnames or []
                missing = CSV_FIELDS[rel] - set(fields)
                if missing:
                    self.error(rel, f"缺少列：{', '.join(sorted(missing))}")
                if len(fields) != len(set(fields)):
                    self.error(rel, "表头包含重复列")
                rows = []
                try:
                    for n, row in enumerate(reader, start=2):
                        if None in row:
                            self.error(f"{rel}:{n}", "字段数多于表头；检查 CSV 引号")
                        if any(clean(v) for k, v in row.items() if k is not None):
                            rows.append(row)
                except csv.Error as exc:
                    self.error(rel, f"CSV 无效：{exc}")
                self.rows[rel] = rows
        return self

    def unique(self, rows, field, rel):
        seen = set()
        for n, row in enumerate(rows, 2):
            key = clean(row.get(field))
            if not key:
                self.error(f"{rel}:{n}", f"缺少 {field}")
            elif key in seen:
                self.error(f"{rel}:{n}", f"重复 {field}={key}")
            seen.add(key)

    def validate(self):
        p = self.project
        if p.get("schema_version") != 1:
            self.error("config/project.json", "schema_version 必须为 1")
        if p.get("timezone") != "Asia/Shanghai":
            self.error("config/project.json", "timezone 必须为 Asia/Shanghai")
        start = self.day(p.get("start_date"), "project.start_date", True)
        end = self.day(p.get("end_date"), "project.end_date", True)
        if start and end and end < start:
            self.error("config/project.json", "end_date 早于 start_date")
        for field, expected in (("average_daily_hours", 6), ("weekly_hours", 42), ("theory_fraction", 0.5)):
            if p.get(field) != expected:
                self.warnings.append(f"project.{field}={p.get(field)!r}；本培养计划当前约定值为 {expected}，请核对是否为用户新调整。")
        offsets = p.get("review_offsets_days", [1, 3, 7, 14, 30, 60, 90])
        if not isinstance(offsets, list) or not offsets or any(type(x) is not int or x < 1 for x in offsets) or offsets != sorted(set(offsets)):
            self.error("project.review_offsets_days", "必须为递增、去重的正整数数组")

        reading = self.current_reading
        if reading.get("schema_version") != 1:
            self.error("state/current_reading.json", "schema_version 必须为 1")
        original_hash = clean(reading.get("original_sha256"))
        if original_hash and not re.fullmatch(r"[0-9a-fA-F]{64}", original_hash):
            self.error("current_reading.original_sha256", "若填写，必须是原件的 64 位十六进制 SHA-256")
        position = reading.get("position")
        if not isinstance(position, dict):
            self.error("current_reading.position", "必须为对象；未知页码和章节用 null")
        else:
            page = position.get("pdf_page")
            if page not in (None, "") and (type(page) is not int or page < 1):
                self.error("current_reading.position.pdf_page", "PDF 页序必须为空或从 1 开始的正整数")
            has_position = page not in (None, "") or any(clean(position.get(k)) for k in ("printed_page_label", "section"))
            if has_position and not clean(reading.get("position_evidence_ref")):
                self.error("current_reading.position_evidence_ref", "实际阅读位置须有用户反馈或可核验记录；计划位置请写 next_step")
        questions = reading.get("open_questions", [])
        if not isinstance(questions, list) or any(not isinstance(q, str) for q in questions):
            self.error("current_reading.open_questions", "必须为问题字符串数组；尚未登记时用空数组")

        tasks = self.rows.get("progress/tasks.csv", [])
        self.unique(tasks, "task_id", "tasks")
        for row in tasks:
            label = f"task {row.get('task_id', '?')}"
            status = clean(row.get("status"))
            if status not in TASK_STATUSES:
                self.error(label, f"未知 status={status!r}")
            self.day(row.get("planned_date"), label + ".planned_date")
            completed = self.day(row.get("completed_date"), label + ".completed_date", status == "completed")
            if status == "completed" and not clean(row.get("evidence_ref")):
                self.error(label, "completed 必须有 evidence_ref；不得由计划日期推定完成")
            if completed and status != "completed":
                self.error(label, "只有 completed 状态才能填写 completed_date")
            if completed and completed > self.as_of:
                self.error(label, "completed_date 不能晚于核验日")
            for field in ("theory_minutes", "practice_minutes"):
                self.minutes(row.get(field), label + "." + field)

        reviews = self.rows.get("progress/reviews.csv", [])
        self.unique(reviews, "review_id", "reviews")
        for row in reviews:
            label = f"review {row.get('review_id', '?')}"
            status = clean(row.get("status"))
            if status not in REVIEW_STATUSES:
                self.error(label, f"未知 status={status!r}")
            learned = self.day(row.get("learned_date"), label + ".learned_date", status == "active")
            last = self.day(row.get("last_review_date"), label + ".last_review_date")
            due = self.day(row.get("due_date"), label + ".due_date")
            if status == "candidate" and any((learned, last, due, clean(row.get("mastery_level")))):
                self.error(label, "candidate 尚未学习，不得填写学习日、测试日、掌握度或到期日")
            if due and not learned:
                self.error(label, "到期复习必须以实际 learned_date 为依据")
            if status == "active" and learned and not due:
                self.warnings.append(f"{label}: 已有学习日期，但尚未指定下次复习日期；请根据真实测试结果安排。")
            if status == "baseline_needed" and due:
                self.error(label, "待基线诊断不得生成到期日")
            if learned and learned > self.as_of:
                self.error(label, "learned_date 不能晚于核验日")
            if last and (not learned or last < learned or last > self.as_of):
                self.error(label, "last_review_date 必须处于实际学习日至核验日之间")
            if learned and due and due < learned:
                self.error(label, "due_date 不能早于实际学习日")
            if learned and not clean(row.get("evidence_ref")):
                self.error(label, "实际学习记录必须有 evidence_ref")
            mastery = clean(row.get("mastery_level"))
            if mastery and mastery not in {"0", "1", "2", "3", "4"}:
                self.error(label, "mastery_level 必须为空或 0—4")

        sessions = self.rows.get("progress/daily_log.csv", [])
        self.unique(sessions, "session_id", "daily_log")
        intervals = {}
        totals = {}
        for row in sessions:
            label = f"session {row.get('session_id', '?')}"
            day = self.day(row.get("date"), label + ".date", True)
            if day and day > self.as_of:
                self.error(label, "实际学习日志不得填写未来日期")
            category = clean(row.get("category"))
            if category not in {"theory", "practice"}:
                self.error(label, "category 只能为 theory 或 practice；同一时段只归一个类别")
            minutes = self.minutes(row.get("minutes"), label + ".minutes", True, True)
            if not clean(row.get("evidence_ref")):
                self.error(label, "实际用时须有用户反馈或成果的 evidence_ref")
            if day and minutes is not None:
                totals[day] = totals.get(day, 0) + minutes
            begin, finish = clean(row.get("start_time")), clean(row.get("end_time"))
            if not begin and not finish:
                if "self_report_total" not in clean(row.get("notes")):
                    self.error(label, "只报告总分钟时在 notes 标明 self_report_total；不得编造起止时间")
                else:
                    self.warnings.append(f"{label}: 采用用户报告的总分钟，无法校验时间段重叠；请确认未重复计时。")
            elif not begin or not finish:
                self.error(label, "start_time/end_time 须同时提供或同时留空")
            else:
                parsed = []
                for field, value in (("start_time", begin), ("end_time", finish)):
                    if field == "end_time" and value == "24:00":
                        parsed.append(1440)
                    elif not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", value):
                        self.error(label + "." + field, "时间必须为 HH:MM；起点 00:00—23:59，终点另可用 24:00")
                        parsed.append(None)
                    else:
                        hour, minute = map(int, value.split(":"))
                        parsed.append(hour * 60 + minute)
                if None not in parsed:
                    start_min, end_min = parsed
                    if end_min <= start_min:
                        self.error(label, "end_time 必须晚于 start_time；跨午夜请拆成两天记录")
                    elif minutes is not None and minutes != end_min - start_min:
                        self.error(label, "minutes 与实际起止时间不符；休息请拆分时段")
                    if day and end_min > start_min:
                        intervals.setdefault(day, []).append((start_min, end_min, label))
        for day, periods in intervals.items():
            latest_end, previous = -1, ""
            for begin, finish, label in sorted(periods):
                if begin < latest_end:
                    self.error(label, f"{day} 与 {previous} 的时间重叠；理论/实践不得重复计时")
                if finish > latest_end:
                    latest_end, previous = finish, label
        for day, minutes in totals.items():
            if minutes > 1440:
                self.error("daily_log", f"{day} 合计超过 24 小时，存在记录错误或重复")

        universe = self.rows.get("research/universe.csv", [])
        seen = set()
        for row in universe:
            company = clean(row.get("company_id"))
            bond = clean(row.get("bond_code"))
            label = f"universe {company or '?'} / {bond or 'company'}"
            if not company or not clean(row.get("company_name")):
                self.error(label, "缺少 company_id 或 company_name")
            if (company, bond) in seen:
                self.error(label, "公司/债券组合重复")
            seen.add((company, bond))
            status = clean(row.get("eligibility_status"))
            bond_status = clean(row.get("bond_status"))
            if status not in ELIGIBILITY_STATUSES:
                self.error(label, f"未知 eligibility_status={status!r}")
            if bond_status not in BOND_STATUSES:
                self.error(label, f"未知 bond_status={bond_status!r}")
            checked = self.day(row.get("eligibility_as_of"), label + ".eligibility_as_of", status in {"eligible", "excluded_short_maturity"})
            maturity = self.day(row.get("maturity_date"), label + ".maturity_date", status in {"eligible", "excluded_short_maturity"})
            if checked and checked > self.as_of:
                self.error(label, "eligibility_as_of 不得晚于核验日")
            if status in {"eligible", "excluded_short_maturity"} and (not bond or not clean(row.get("source_ref"))):
                self.error(label, "债券筛选结论须有具体 bond_code 及 source_ref")
            if status == "eligible":
                if bond_status != "active":
                    self.error(label, "eligible 要求 bond_status=active，未知状态不得视为存续")
                if maturity and checked and maturity <= add_years(checked, 1):
                    self.error(label, "筛选当日剩余法定期限不超过一个日历年")
                if maturity and maturity <= add_years(self.as_of, 1):
                    self.error(label, "截至核验日已不超过一个日历年，须先更新券池状态")
                if checked and checked < self.as_of:
                    self.warnings.append(f"{label}: 状态依据截至 {checked}，使用前应复核最新赎回/摘牌等公告。")
            if status == "excluded_short_maturity" and maturity and checked and maturity > add_years(checked, 1):
                self.error(label, "excluded_short_maturity 与筛选当日的到期日不符")
        if self.errors:
            return self
        bonds = self.rows.get("research/coverage/bonds.csv", [])
        issuers = self.rows.get("research/coverage/issuers.csv", [])
        companies = self.rows.get("research/coverage/companies.csv", [])
        self.unique(bonds, "code", "coverage/bonds")
        self.unique(issuers, "issuer", "coverage/issuers")
        links = {}
        for row in bonds:
            links.setdefault(row["issuer"], set()).add(row["code"])
            if row["eligibility"] == "合格":
                audit = self.day(row["as_of"], row["code"], True)
                maturity = self.day(row["maturity"], row["code"], True)
                if audit and maturity and maturity <= add_years(audit, 1):
                    self.error(row["code"], "审计日剩余期限须严格超过一年")
        if links != {r["issuer"]: set(r["bonds"].split("|")) for r in issuers}:
            self.error("coverage", "逐券与发行人清单不一致")
        if len(companies) != len({(r["chain"], r["code"]) for r in companies}):
            self.error("coverage", "同链公司重复")
        for row in companies:
            required_company = row["annual_scope"] == "八模块必修"
            if row["annual_scope"] not in {"产业比较", "八模块必修"} or required_company != bool(re.fullmatch(r"M(0[1-9]|1[0-2])", row["delivery_month"])):
                self.error(row["code"], "全年必修范围与验收月不一致")
        for group, required in ((companies, ("定位", "产品技术资源", "上下游", "竞争", "经营产能", "财务质量", "预测", "逻辑风险", "交付及答辩索引")),
                                (bonds, ("条款及事件", "信用偿付", "估值比较", "结论与跟踪")),
                                (issuers, ("主业与同业", "三年及最新一期财务", "债务与现金流", "条款与风险"))):
            for row in group:
                if row["status"] == "已完成" and (row.get("eligibility") == "待核实" or not all(clean(row[k]) for k in (*required, "evidence"))):
                    self.error("coverage", "缺少研究模块或完成证据")
        return self

    def rolling_hours(self):
        first = self.as_of - timedelta(days=6)
        sums = {"theory": 0, "practice": 0}
        days = set()
        for row in self.rows.get("progress/daily_log.csv", []):
            try:
                day = date.fromisoformat(clean(row.get("date")))
                category = clean(row.get("category"))
                if first <= day <= self.as_of and category in sums:
                    sums[category] += int(row["minutes"])
                    days.add(day)
            except (ValueError, TypeError, KeyError):
                pass
        return first, sums, len(days)


def table(headers, rows):
    def cell(value):
        return str(value if value is not None else "").replace("|", "\\|").replace("\r", " ").replace("\n", " / ") or "—"
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
    lines.extend("| " + " | ".join(cell(v) for v in row) + " |" for row in rows)
    return "\n".join(lines).replace("[年度执行表](execution.md)", "[年度执行表](plans/execution.md)")


def git_state(root):
    def run(*args):
        result = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, timeout=10, check=False)
        return result.stdout.strip() if result.returncode == 0 else None
    try:
        top = run("rev-parse", "--show-toplevel")
        if not top or Path(top).resolve() != root:
            return "尚未识别为独立 Git 仓库；本文件仅为待导入的显式快照。"
        head = run("rev-parse", "HEAD") or "尚无提交"
        branch = run("rev-parse", "--abbrev-ref", "HEAD") or "未知"
        status = run("status", "--porcelain", "--untracked-files=normal")
        dirty = "未知" if status is None else ("是" if status else "否")
        return f"导出前 commit：`{head}`；分支：`{branch}`；导出前工作区有未提交改动：{dirty}。本次导出文件尚未计入该 commit，保存后需由使用者审阅并提交。"
    except (OSError, subprocess.SubprocessError):
        return "未取得 Git 状态；请在桌面端核验仓库。该情况不妨碍读取本快照。"


def render_context(records):
    r = records
    now = datetime.now(SHANGHAI).isoformat(timespec="seconds")
    first, minutes, day_count = r.rolling_hours()
    lines = [
        "# ResearchOS：提供给 ChatGPT 与 Codex 的研究上下文", "",
        f"信息筛选基准日：**{r.as_of.isoformat()}（北京时间）**。导出时间：`{now}`。", "",
        "这是文件快照，不表示两个应用自动共享记忆。开始安排任务前，先核对基准日、用户最新反馈及本文所列来源版本。只读到此文件时，不得声称已读取本地原件或 GitHub 的最新内容。", "",
        git_state(r.root), "",
        "## 执行约定", "",
        "工作外学习平均每天 6 小时，每周目标 42 小时；理论/实践按滚动一周约各 21 小时。支持轻量日、恢复日和强化日；未完成时缩减范围或重排，不制造补课债务。一个时段只归一个类别。", "",
        "完成状态、实际用时、掌握度和复习日期均以用户反馈或可核验成果为依据。计划下发不等于完成。剩余法定期限不超过一个日历年的债券不安排债券专项学习；其发行人及没有转债的关键公司，仍可按产业链问题立即开展公司研究。", "",
        "## 集成状态", "", "```json", json.dumps(r.workspace, ensure_ascii=False, indent=2), "```", "",
        "## 当前阅读对象与位置", "",
        "阅读位置按真实反馈记录，不代表已理解或掌握。原件和可读副本应核对同一 SHA-256 及版本；本文不嵌入材料全文，需另读 materials/index.csv 和对应材料。", "",
        "```json", json.dumps(r.current_reading, ensure_ascii=False, indent=2), "```", "",
        "## 滚动七日的已记录用时", "",
        f"窗口：{first}—{r.as_of}；有学习时段记录的日期：{day_count} 天。仅汇总 daily_log，绝不叠加 tasks 中的计划分钟。", "",
        f"理论已记录 {minutes['theory'] / 60:.2f} 小时，实践已记录 {minutes['practice'] / 60:.2f} 小时；合计 {(minutes['theory'] + minutes['practice']) / 60:.2f} 小时。缺少日志不代表用户实际学习为零；记录不足时不得判断是否达标。", "",
        "## 当前周计划（原文）", "", r.texts.get("plans/current_week.md", "").strip(), "",
        "## 最近已确认完成", "",
    ]
    overview = []
    for file, label in (("bonds", "转债"), ("issuers", "发行人")):
        rows = r.rows.get(f"research/coverage/{file}.csv", [])
        eligible = [row for row in rows if row["eligibility"] == "合格"]
        overview.append([label, str(sum(row["status"] == "已完成" for row in eligible)), str(len(eligible)), str(len(rows) - len(eligible))])
    for chain in ("半导体", "有色"):
        focus = [row for row in r.rows.get("research/coverage/companies.csv", []) if row["chain"] == chain and row["annual_scope"] == "八模块必修"]
        overview.append([chain + "年度八模块必修", str(sum(row["status"] == "已完成" for row in focus)), str(len(focus)), "—"])
    lines[-2:] = ["## 覆盖率台账", "", table(["范围", "已完成", "合格或重点", "资格待核"], overview),
                  "", "完整未完成清单与快照依据见 research/coverage/ 三表及 README。", "", "## 最近已确认完成", ""]
    completed = sorted(
        [x for x in r.rows.get("progress/tasks.csv", []) if x.get("status") == "completed"],
        key=lambda x: x.get("completed_date", ""), reverse=True,
    )
    if completed:
        lines.extend([
            f"最后实际完成日：**{completed[0]['completed_date']}**。共有 {len(completed)} 项已确认完成记录，下表列出最近 14 项以内的记录；用时仍只以 daily_log 为准。", "",
            table(["实际完成日", "ID", "任务", "证据"], [[x.get(k, "") for k in ("completed_date", "task_id", "title", "evidence_ref")] for x in completed[:14]]),
        ])
    else:
        lines.append("尚无完成确认记录；这不等于用户没有学习。须根据用户实际反馈或可核验成果补录，不按计划日期推定完成。")
    lines.extend(["", "## 待处理任务", ""])
    tasks = [x for x in r.rows.get("progress/tasks.csv", []) if x.get("status") not in {"completed", "superseded"}]
    lines.append(table(["ID", "计划日", "任务", "状态", "说明"], [[x.get(k, "") for k in ("task_id", "planned_date", "title", "status", "notes")] for x in tasks]) if tasks else "当前没有已登记的待处理任务。")
    lines.extend(["", "## 复习与基线诊断", ""])
    reviews = r.rows.get("progress/reviews.csv", [])
    due = [x for x in reviews if x.get("status") == "active" and clean(x.get("due_date")) and date.fromisoformat(x["due_date"]) <= r.as_of]
    lines.append(f"已登记的到期复习：{len(due)} 项。候选知识和待基线诊断项不算到期复习。")
    lines.extend(["", table(["ID", "问题", "状态", "实际学习日", "最近测试日", "掌握度", "下次日期", "证据"], [[x.get(k, "") for k in ("review_id", "question", "status", "learned_date", "last_review_date", "mastery_level", "due_date", "evidence_ref")] for x in reviews]) if reviews else "尚未登记复习项目。", "", "## 历史教学候选（筛选日期见各行，全市场台账另列）", ""])
    universe = r.rows.get("research/universe.csv", [])
    lines.append(table(["公司", "行业", "债券代码", "到期日", "债券状态", "筛选日", "资格", "来源", "说明"], [[x.get(k, "") for k in ("company_name", "industry", "bond_code", "maturity_date", "bond_status", "eligibility_as_of", "eligibility_status", "source_ref", "notes")] for x in universe]) if universe else "尚未登记研究对象。")
    lines.extend(["", "## 总计划（包含月度表，原文）", "", r.texts.get("plans/master_plan.md", "").strip(), "", "## 导出时的核验提示", ""])
    lines.extend([f"- {x}" for x in r.warnings] or ["结构校验通过。结构正确不代表公司事实、市场价格或投资判断已获得外部核验。"])
    lines.extend(["", "## 年度执行排程", "", r.texts.get("plans/execution.md", "").strip()])
    lines.extend(["", "## 来源文件与校验摘要", "", table(["路径", "SHA-256"], [[rel, r.hashes[rel]] for rel in SOURCES if rel in r.hashes]), "", "更新流程：先确认实际反馈与原始证据 → 修改对应源文件 → validate → export-context → 审阅差异 → 在已确认的私有仓库提交。此工具只导出文件，不提交或推送，也不会自动同步至另一应用。", ""])
    lines.extend(["## 原始资料索引（全文）", "", r.texts.get("docs/source_index.md", "").strip(), ""])
    return "\n".join(lines).replace("[年度执行表](execution.md)", "[年度执行表](plans/execution.md)")


def parse_day(value):
    try:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            raise ValueError
        return date.fromisoformat(value)
    except ValueError:
        raise argparse.ArgumentTypeError("日期须为有效的 YYYY-MM-DD")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1], help="ResearchOS 根目录，默认脚本的上级目录")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("validate", "export-context"):
        command = commands.add_parser(name)
        command.add_argument("--as-of", type=parse_day, default=None, help="核验日 YYYY-MM-DD；默认北京时间当天")
    args = parser.parse_args(argv)
    as_of = args.as_of or datetime.now(SHANGHAI).date()
    records = Records(args.root, as_of).load().validate()
    for warning in records.warnings:
        print("WARNING:", warning)
    for error in records.errors:
        print("ERROR:", error, file=sys.stderr)
    if records.errors:
        print(f"核验未通过：{len(records.errors)} 个错误。未写入任何文件。", file=sys.stderr)
        return 1
    if args.command == "export-context":
        output = records.root / "CHATGPT_CONTEXT.md"
        if output.is_symlink():
            print("ERROR: CHATGPT_CONTEXT.md 为符号链接，拒绝覆盖。", file=sys.stderr)
            return 1
        output.write_text(render_context(records), encoding="utf-8")
        print(f"已导出：{output}")
    else:
        print(f"核验通过：{as_of}；{len(records.warnings)} 条提示。未修改源文件。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
