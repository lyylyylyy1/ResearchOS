"""Behavior checks for records that must never be fabricated or double counted."""
import csv
import importlib.util
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import date
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "researchos.py"
SPEC = importlib.util.spec_from_file_location("researchos", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class RecordBehaviorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        for rel in MODULE.SOURCES:
            (self.root / rel).parent.mkdir(parents=True, exist_ok=True)
        self.write("config/project.json", json.dumps({
            "schema_version": 1, "timezone": "Asia/Shanghai",
            "start_date": "2026-12-10", "end_date": "2027-12-09",
            "average_daily_hours": 6, "weekly_hours": 42, "theory_fraction": 0.5,
            "review_offsets_days": [1, 3, 7, 14, 30, 60, 90],
        }))
        self.write("state/workspace.json", '{"integration_status": "not_deployed"}')
        self.write("state/current_reading.json", json.dumps({
            "schema_version": 1, "document_id": None, "title": None,
            "original_path": None, "original_sha256": None, "original_url": None,
            "readable_path": None,
            "position": {"pdf_page": None, "printed_page_label": None, "section": None},
            "position_evidence_ref": None, "understanding_status": "unconfirmed",
            "open_questions": [], "next_step": None, "updated_at": None,
            "notes": "尚未选定实际学习文件；不能推定已读。",
        }, ensure_ascii=False))
        self.write("plans/execution.md", "# 年度执行排程")
        self.write("plans/master_plan.md", "# 总计划\n\n测试月度表\n")
        self.write("plans/current_week.md", "# 本周\n\n尚未确认完成。\n")
        self.write("docs/source_index.md", "# 原始资料索引\n\nS15 测试资料：https://example.invalid/test-source.pdf\n")
        for rel in MODULE.CSV_FIELDS:
            self.csv(rel, [])

    def tearDown(self):
        self.temp.cleanup()

    def write(self, rel, content):
        (self.root / rel).write_text(content, encoding="utf-8")

    def csv(self, rel, rows):
        fields = sorted(MODULE.CSV_FIELDS[rel])
        buffer = io.StringIO(newline="")
        writer = csv.DictWriter(buffer, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
        self.write(rel, buffer.getvalue())

    def records(self, as_of=date(2026, 12, 10)):
        return MODULE.Records(self.root, as_of).load().validate()

    def test_completion_requires_actual_date_and_evidence(self):
        self.csv("progress/tasks.csv", [{
            "task_id": "D01", "title": "任务", "status": "completed",
            "planned_date": "2026-12-10", "completed_date": "", "evidence_ref": "",
        }])
        errors = self.records().errors
        self.assertTrue(any("completed_date" in x for x in errors))
        self.assertTrue(any("evidence_ref" in x for x in errors))

    def test_unlearned_review_cannot_be_due(self):
        self.csv("progress/reviews.csv", [{
            "review_id": "K01", "question": "问题", "status": "candidate",
            "due_date": "2026-12-11",
        }])
        errors = self.records().errors
        self.assertTrue(any("candidate" in x for x in errors))
        self.assertTrue(any("实际 learned_date" in x for x in errors))

    def test_theory_and_practice_cannot_share_same_hour(self):
        self.csv("progress/daily_log.csv", [{
            "session_id": name, "date": "2026-12-10",
            "start_time": "19:00", "end_time": "20:00",
            "category": category, "minutes": "60", "evidence_ref": "用户当日反馈",
        } for name, category in [("L01", "theory"), ("L02", "practice")]])
        self.assertTrue(any("重叠" in x for x in self.records().errors))

    def test_total_only_report_is_retained_without_invented_times(self):
        self.csv("progress/daily_log.csv", [{
            "session_id": "L01", "date": "2026-12-10",
            "category": "theory", "minutes": "90",
            "evidence_ref": "用户当日反馈", "notes": "self_report_total",
        }])
        before = (self.root / "progress/daily_log.csv").read_bytes()
        records = self.records()
        self.assertEqual(records.errors, [])
        self.assertTrue(any("无法校验" in x for x in records.warnings))
        self.assertEqual(records.rolling_hours()[1], {"theory": 90, "practice": 0})
        self.assertEqual((self.root / "progress/daily_log.csv").read_bytes(), before)

    def test_exact_calendar_anniversary_and_one_day_less(self):
        common = {
            "company_id": "example", "company_name": "测试公司", "industry": "测试",
            "bond_code": "example-bond", "bond_status": "active",
            "eligibility_as_of": "2026-12-10", "eligibility_status": "eligible",
            "source_ref": "纯测试记录，不是真实证券",
        }
        self.csv("research/universe.csv", [{**common, "maturity_date": "2027-12-11"}])
        self.assertEqual(self.records().errors, [])
        self.csv("research/universe.csv", [{**common, "maturity_date": "2027-12-10"}])
        self.assertTrue(any("一个日历年" in x for x in self.records().errors))
        self.assertEqual(MODULE.add_years(date(2028, 2, 29), 2), date(2030, 2, 28))

    def test_export_writes_only_context_and_does_not_claim_completion(self):
        before = {p: (self.root / p).read_bytes() for p in MODULE.SOURCES}
        with redirect_stdout(io.StringIO()):
            result = MODULE.main(["--root", str(self.root), "export-context", "--as-of", "2026-12-10"])
        self.assertEqual(result, 0)
        for path, original in before.items():
            self.assertEqual((self.root / path).read_bytes(), original)
        context = (self.root / "CHATGPT_CONTEXT.md").read_text(encoding="utf-8")
        self.assertIn("计划下发不等于完成", context)
        self.assertIn("测试月度表", context)
        self.assertIn("记录不足时不得判断是否达标", context)
        self.assertIn("尚无完成确认记录", context)
        self.assertIn("https://example.invalid/test-source.pdf", context)
        self.assertIn("docs/source_index.md", context)
        self.assertIn("research/coverage/bonds.csv", MODULE.SOURCES)

    def test_current_reading_requires_evidence_and_exports_separately(self):
        reading = json.loads((self.root / "state/current_reading.json").read_text(encoding="utf-8"))
        reading.update(document_id="test-document", title="测试原件", original_sha256="a" * 64)
        reading["position"]["pdf_page"] = 25
        self.write("state/current_reading.json", json.dumps(reading, ensure_ascii=False))
        self.assertTrue(any("position_evidence_ref" in x for x in self.records().errors))
        reading["position_evidence_ref"] = "evidence/test-user-feedback.md"
        self.write("state/current_reading.json", json.dumps(reading, ensure_ascii=False))
        before = (self.root / "state/current_reading.json").read_bytes()
        records = self.records()
        self.assertEqual(records.errors, [])
        self.assertEqual(records.workspace, {"integration_status": "not_deployed"})
        context = MODULE.render_context(records)
        self.assertIn("当前阅读对象与位置", context)
        self.assertIn('"pdf_page": 25', context)
        self.assertIn("evidence/test-user-feedback.md", context)
        self.assertIn("不代表已理解或掌握", context)
        self.assertEqual((self.root / "state/current_reading.json").read_bytes(), before)
        for invalid in (0, -1, True, "25"):
            reading["position"]["pdf_page"] = invalid
            self.write("state/current_reading.json", json.dumps(reading, ensure_ascii=False))
            self.assertTrue(any("pdf_page" in x for x in self.records().errors))
        reading["position"]["pdf_page"] = 25
        reading["original_sha256"] = "not-a-hash"
        self.write("state/current_reading.json", json.dumps(reading, ensure_ascii=False))
        self.assertTrue(any("original_sha256" in x for x in self.records().errors))

    def test_completed_history_and_last_date_are_visible(self):
        self.csv("progress/tasks.csv", [{
            "task_id": f"D{number:02}", "title": f"已验证任务 {number}", "status": "completed",
            "completed_date": f"2026-11-{number:02}", "evidence_ref": f"results/D{number:02}.md",
        } for number in range(1, 16)])
        records = self.records()
        self.assertEqual(records.errors, [])
        context = MODULE.render_context(records)
        self.assertIn("最后实际完成日：**2026-11-15**", context)
        self.assertIn("results/D15.md", context)
        self.assertIn("results/D02.md", context)
        self.assertNotIn("results/D01.md", context)

    def test_parent_git_repository_is_not_used_as_project(self):
        result = MODULE.subprocess.CompletedProcess([], 0, stdout=str(self.root.parent) + "\n", stderr="")
        with patch.object(MODULE.subprocess, "run", return_value=result) as git_run:
            text = MODULE.git_state(self.root)
        self.assertIn("尚未识别为独立 Git 仓库", text)
        self.assertEqual(git_run.call_count, 1)


if __name__ == "__main__":
    unittest.main()
