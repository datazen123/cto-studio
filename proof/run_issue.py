#!/usr/bin/env python3
"""Proof run: work one backlog issue with the studio, headless, and measure it.

  python3 proof/run_issue.py --issue 2 --base <branch> --branch <new-branch>

Starts a Claude Code session with only the studio plugin and an allowlist of tools
(dontAsk mode: anything else is refused). The session runs /cto-studio:ship-a-feature.
Cost, duration, turns and per-model usage come from Claude Code's JSON output.
Pushing and opening the PR is done here, by this script, not by the agent.
"""

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "proof" / "runs"

TOOLS = [
    "Read", "Grep", "Glob", "Edit", "Write", "Agent", "Task", "Skill", "TodoWrite",
    "Bash(cd:*)", "Bash(uv run:*)", "Bash(uv sync:*)", "Bash(python3:*)", "Bash(ls:*)",
    "Bash(git add:*)", "Bash(git commit:*)", "Bash(git diff:*)", "Bash(git log:*)",
    "Bash(git status:*)", "Bash(git show:*)", "Bash(npm test:*)", "Bash(npm run build:*)",
    "Bash(grep:*)", "Bash(cat:*)", "Bash(head:*)", "Bash(tail:*)", "Bash(wc:*)", "Bash(echo:*)",
    "Bash(sed -n:*)", "Bash(find:*)", "Bash(sort:*)", "Bash(true:*)", "Bash(pwd:*)", "Bash(git branch:*)",
    "Bash(git rev-parse:*)", "Bash(mkdir:*)", "Bash(timeout:*)",
]

PROMPT = """Run the /cto-studio:ship-a-feature skill for GitHub issue #{gh} (backlog file {file}; the file's
`id:` is the backlog number, GitHub issue #{gh} is the one to reference).
You are already on branch {branch}; its base is {base}. Do not create or switch branches.
Follow the skill exactly with these local adjustments:
- Step 7: record every agent call with `python3 studio/time/studio_time.py agent ...`, using --issue {gh} and the
  token count and duration each agent reported. Use --tests-added on the test-writer record, --findings for
  reviewer findings, --verdict for reviewer verdicts and --rework on records after a review loop.
- Step 8: do NOT push or open a PR. Instead write the PR body to proof/prs/issue-{gh}.md and commit it.
- Update STATUS.md in the same PR (one line under "Shipped" or "Blocked").
- Call every agent in the FOREGROUND (run_in_background: false) and wait for its result. Do not end your
  turn while any agent is running.
- When recording with studio_time.py, --model is the model in that agent's file under studio/agents/.
- Bash runs in dontAsk mode with an allowlist. If a command is refused, rephrase it with plain
  commands (cd, uv run, git add/commit/diff/log/status, python3, grep, cat) before giving up.
Stop when the work is committed. End your reply with a 3-line summary: verdicts, tests added, anything a human must decide.
"""


def sh(*cmd: str, check: bool = True) -> str:
    return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, check=check).stdout.strip()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--issue", type=int, required=True, help="GitHub issue number")
    ap.add_argument("--file", required=True, help="backlog file path")
    ap.add_argument("--base", required=True)
    ap.add_argument("--branch", required=True)
    ap.add_argument("--model", default="sonnet", help="main-session model (orchestrator)")
    ap.add_argument("--budget", type=float, default=10.0)
    a = ap.parse_args()

    sh("git", "checkout", "-q", a.base)
    sh("git", "checkout", "-q", "-B", a.branch)
    start_sha = sh("git", "rev-parse", "HEAD")
    prompt = PROMPT.format(gh=a.issue, file=a.file, branch=a.branch, base=a.base)
    cmd = ["claude", "-p", "--plugin-dir", str(ROOT / "studio"), "--model", a.model,
           "--output-format", "json", "--permission-mode", "dontAsk", "--allowedTools", *TOOLS,
           "--max-budget-usd", str(a.budget), prompt]
    t0 = time.time()
    p = subprocess.run(cmd, cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=5400, check=False)
    wall = round(time.time() - t0)
    try:
        out = json.loads(p.stdout)
    except json.JSONDecodeError:
        out = {"is_error": True, "result": (p.stdout + p.stderr)[-4000:]}

    commits = sh("git", "log", "--oneline", f"{start_sha}..HEAD").splitlines()
    stat = sh("git", "diff", "--shortstat", f"{start_sha}..HEAD")
    tests = subprocess.run("cd sandbox-app && uv run -q pytest -q 2>&1 | tail -1", shell=True, cwd=ROOT,
                           capture_output=True, text=True, check=False).stdout.strip()
    rec = {
        "issue": a.issue, "branch": a.branch, "base": a.base, "orchestrator_model": a.model,
        "is_error": out.get("is_error"), "subtype": out.get("subtype"),
        "cost_usd": round(out.get("total_cost_usd") or 0, 4), "duration_s": round((out.get("duration_ms") or 0) / 1000),
        "wall_s": wall, "turns": out.get("num_turns"), "model_usage": out.get("modelUsage"),
        "permission_denials": out.get("permission_denials"),
        "commits": commits, "diffstat": stat, "tests_after": tests, "summary": (out.get("result") or "")[-3000:],
    }
    RUNS.mkdir(parents=True, exist_ok=True)
    (RUNS / f"issue-{a.issue}.json").write_text(json.dumps(rec, indent=2) + "\n")
    print(json.dumps({k: rec[k] for k in ("issue", "is_error", "cost_usd", "duration_s", "turns", "diffstat", "tests_after")}))
    sys.exit(1 if out.get("is_error") else 0)


if __name__ == "__main__":
    main()
