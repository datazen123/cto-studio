import importlib.util
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

SPEC = importlib.util.spec_from_file_location(
    "studio_time", Path(__file__).resolve().parents[1] / "time" / "studio_time.py"
)
st = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(st)


class TimeLedgerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        st.DATA, st.HUMAN, st.AGENTS, st.CI, st.TIMER = (
            d, d / "h.jsonl", d / "a.jsonl", d / "c.jsonl", d / ".t.json")

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *args):
        buf = io.StringIO()
        with redirect_stdout(buf):
            st.main(list(args))
        return buf.getvalue()

    def test_report_projects_from_measured_minutes(self):
        self.run_cli("agent", "--issue", "2", "--agent", "planner", "--model", "sonnet",
                     "--tokens", "1000000", "--seconds", "60")
        self.run_cli("log", "10", "review", "--issue", "2")
        self.run_cli("log", "20", "decide", "--issue", "2")
        r = json.loads(self.run_cli("report", "--format", "json"))
        self.assertEqual(r["human_minutes_total"], 30)
        self.assertEqual(r["per_issue"]["2"]["cost_usd"], 5.4)
        p = r["projection"]
        self.assertEqual(p["avg_human_min_per_issue_measured"], 30.0)
        fixed = p["fixed_minutes_per_week_assumed"]
        self.assertEqual(p["hours_per_week"], round((30 * 12 + fixed) / 60, 1))

    def test_no_projection_without_human_minutes(self):
        self.run_cli("agent", "--issue", "2", "--agent", "planner", "--model", "haiku",
                     "--tokens", "10", "--seconds", "1")
        r = json.loads(self.run_cli("report", "--format", "json"))
        self.assertIsNone(r["projection"])
        self.assertIn("not available", self.run_cli("report"))

    def test_verify_numbers(self):
        d = Path(self.tmp.name)
        (d / "f.json").write_text(json.dumps({"hours": 14.5, "prs": 12}))
        (d / "ok.md").write_text("We merged 12 PRs; load was 14.5 hours.")
        (d / "bad.md").write_text("We merged 12 PRs and saved 60% of time.")
        self.assertIn("verified", self.run_cli("verify-numbers", str(d / "ok.md"), str(d / "f.json")))
        with self.assertRaises(SystemExit):
            self.run_cli("verify-numbers", str(d / "bad.md"), str(d / "f.json"))
