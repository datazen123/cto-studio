"""Tests for studio hooks. Run: python3 -m unittest discover -s studio/tests"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HOOKS = Path(__file__).resolve().parents[1] / "hooks"
sys.path.insert(0, str(HOOKS))
import guard_git  # noqa: E402
import scan_secrets  # noqa: E402

# Fake secrets are assembled at runtime so this file never contains one.
FAKE_AWS = "AKIA" + "ABCDEFGHIJKLMNOP"
FAKE_GH = "ghp_" + "a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8"
FAKE_ANT = "sk-ant-" + "api03-" + "x" * 30


def run_hook(script: str, event: dict, cwd: Path) -> subprocess.CompletedProcess:
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(cwd)}
    return subprocess.run(
        [sys.executable, str(HOOKS / script)], input=json.dumps(event),
        capture_output=True, text=True, cwd=cwd, env=env, check=False,
    )


def git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


class SecretScanTests(unittest.TestCase):
    def test_patterns_catch_known_formats(self):
        for s in (FAKE_AWS, FAKE_GH, FAKE_ANT, 'api_key = "Zx9Qw8Er7Ty6Ui5Op4As"'):  # studio-allow-secret (fake test value)
            self.assertTrue(scan_secrets.scan_text(s, "x"), s)

    def test_ignores_normal_code_and_demo_keys(self):
        text = 'headers = {"x-api-key": key}\nAPI_KEYS=demo-key-a:tenant-demo-a\nos.environ["GEMINI_API_KEY"]'
        self.assertEqual(scan_secrets.scan_text(text, "x"), [])

    def test_blocks_commit_with_staged_secret(self):
        with tempfile.TemporaryDirectory() as d:
            repo = Path(d)
            git(repo, "init", "-q")
            (repo / "config.py").write_text(f'KEY = "{FAKE_AWS}"\n')
            git(repo, "add", "config.py")
            r = run_hook("scan_secrets.py", {"tool_input": {"command": "git commit -m x"}}, repo)
            self.assertEqual(r.returncode, 2)
            self.assertIn("AWS access key", r.stderr)

    def test_blocks_staged_env_file(self):
        with tempfile.TemporaryDirectory() as d:
            repo = Path(d)
            git(repo, "init", "-q")
            (repo / ".env").write_text("X=1\n")
            git(repo, "add", ".env")
            r = run_hook("scan_secrets.py", {"tool_input": {"command": "git add . && git commit -m x"}}, repo)
            self.assertEqual(r.returncode, 2)

    def test_ignores_non_commit_commands(self):
        with tempfile.TemporaryDirectory() as d:
            r = run_hook("scan_secrets.py", {"tool_input": {"command": "ls"}}, Path(d))
            self.assertEqual(r.returncode, 0)


class GuardGitTests(unittest.TestCase):
    P = {"main", "master"}

    def test_refuses_push_to_main(self):
        self.assertIsNotNone(guard_git.check("git push origin main", "feat", self.P))
        self.assertIsNotNone(guard_git.check("git push origin HEAD:main", "feat", self.P))
        self.assertIsNotNone(guard_git.check("git push", "main", self.P))
        self.assertIsNotNone(guard_git.check("cd x && git push -u origin main", "feat", self.P))

    def test_allows_feature_branch(self):
        self.assertIsNone(guard_git.check("git push -u origin feat-12", "feat-12", self.P))
        self.assertIsNone(guard_git.check("git push", "feat-12", self.P))

    def test_refuses_force_and_merge(self):
        self.assertIsNotNone(guard_git.check("git push --force origin feat", "feat", self.P))
        self.assertIsNotNone(guard_git.check("gh pr merge 3 --squash", "feat", self.P))
        self.assertIsNotNone(
            guard_git.check("gh api -X PUT repos/o/r/pulls/3/merge", "feat", self.P)
        )


class LedgerTests(unittest.TestCase):
    def test_appends_metadata_without_secrets(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "studio").mkdir()
            ev = {
                "session_id": "abc", "hook_event_name": "PostToolUse", "tool_name": "Bash",
                "tool_input": {"command": "curl -H x token=supersecretvalue https://x"},
            }
            r = run_hook("ledger.py", ev, root)
            self.assertEqual(r.returncode, 0, r.stderr)
            rec = json.loads((root / "studio" / "ledger.jsonl").read_text().splitlines()[0])
            self.assertEqual(rec["tool"], "Bash")
            self.assertNotIn("supersecretvalue", json.dumps(rec))


if __name__ == "__main__":
    unittest.main()
