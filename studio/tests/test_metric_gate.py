"""Tests for the metric gate. Run: python3 -m unittest discover -s studio/tests"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
import metric_gate  # noqa: E402

CFG = {"higher_is_better": ["recall", "caught"], "lower_is_better": ["false_findings"],
       "must_not_drop": ["recall"]}


class Compare(unittest.TestCase):
    def test_improved(self):
        rows, verdict = metric_gate.compare({"recall": 0.5, "caught": 2, "false_findings": 3},
                                            {"recall": 0.75, "caught": 3, "false_findings": 1}, CFG)
        self.assertEqual(verdict, "improved")
        self.assertIn(("recall", 0.5, 0.75, "better"), rows)
        self.assertIn(("false_findings", 3, 1, "better"), rows)

    def test_nothing_moved_is_no_gain(self):
        _, verdict = metric_gate.compare({"recall": 0.0, "caught": 0}, {"recall": 0.0, "caught": 0}, CFG)
        self.assertEqual(verdict, "no measured gain")

    def test_drop_in_guarded_metric_is_regression_even_if_others_improve(self):
        _, verdict = metric_gate.compare({"recall": 1.0, "caught": 2}, {"recall": 0.9, "caught": 9}, CFG)
        self.assertEqual(verdict, "regressed")

    def test_worse_unguarded_metric_is_mixed(self):
        _, verdict = metric_gate.compare({"recall": 0.5, "false_findings": 1},
                                         {"recall": 0.6, "false_findings": 4}, CFG)
        self.assertEqual(verdict, "mixed")

    def test_new_and_missing_metrics_are_reported_not_scored(self):
        rows, verdict = metric_gate.compare({"recall": 0.5, "old": 1}, {"recall": 0.5, "new": 2}, CFG)
        self.assertIn(("old", 1, None, "missing"), rows)
        self.assertIn(("new", None, 2, "new"), rows)
        self.assertEqual(verdict, "no measured gain")

    def test_table_is_markdown(self):
        rows, verdict = metric_gate.compare({"recall": 0.5}, {"recall": 0.75}, CFG)
        md = metric_gate.table(rows, verdict)
        self.assertIn("| recall | 0.5 | 0.75 | better |", md)
        self.assertIn("**Verdict: improved**", md)


class Cli(unittest.TestCase):
    def run_gate(self, root: Path, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(TOOLS / "metric_gate.py"), *args], cwd=root,
                              capture_output=True, text=True, check=False)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "m.json").write_text(json.dumps({"recall": 0.5, "caught": 1}))
        cfg = {"metrics": {"command": f"{sys.executable} -c \"print(open('m.json').read())\"", **CFG}}
        (self.root / "studio.config.json").write_text(json.dumps(cfg))

    def tearDown(self):
        self.tmp.cleanup()

    def test_baseline_then_compare(self):
        self.assertEqual(self.run_gate(self.root, "baseline", "--issue", "8").returncode, 0)
        (self.root / "m.json").write_text(json.dumps({"recall": 0.75, "caught": 2}))
        p = self.run_gate(self.root, "compare", "--issue", "8")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("**Verdict: improved**", p.stdout)

    def test_regression_exits_2(self):
        self.run_gate(self.root, "baseline", "--issue", "8")
        (self.root / "m.json").write_text(json.dumps({"recall": 0.25, "caught": 1}))
        self.assertEqual(self.run_gate(self.root, "compare", "--issue", "8").returncode, 2)

    def test_no_metrics_configured_is_a_clear_message(self):
        (self.root / "studio.config.json").write_text("{}")
        p = self.run_gate(self.root, "baseline", "--issue", "8")
        self.assertEqual(p.returncode, 1)
        self.assertIn("no \"metrics\" command", p.stderr)

    def test_non_json_output_is_an_error(self):
        (self.root / "studio.config.json").write_text(json.dumps({"metrics": {"command": "echo hello"}}))
        p = self.run_gate(self.root, "baseline", "--issue", "8")
        self.assertEqual(p.returncode, 1)
        self.assertIn("not a JSON object", p.stderr)


if __name__ == "__main__":
    unittest.main()
