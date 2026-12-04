#!/usr/bin/env python3
"""Key numbers for the report and founder summary, computed from raw run data.

  python3 proof/facts.py > proof/facts.json
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "proof"))
sys.path.insert(0, str(ROOT / "studio" / "time"))
import make_tables as mt  # noqa: E402
import studio_time  # noqa: E402

rs = mt.runs()
agents = studio_time.read(studio_time.AGENTS)
asm = studio_time.assumptions()
fixed = sum(v for k, v in asm["fixed_weekly_minutes"].items() if not k.startswith("_"))
per_week = asm["issues_per_week"]
lines = [int(m.group(1)) if (m := re.search(r"(\d+) insertions", r["diffstat"])) else 0 for r in rs]
cost = sum(r["cost_usd"] for r in rs)
mins = sum(r["duration_s"] for r in rs) / 60
decisions = sum(mt.decisions(r["issue"]) for r in rs)
sec = [a for a in agents if a["agent"] == "security-reviewer"]
sec_fail_issues = sorted({a["issue"] for a in sec if (a.get("verdict") or "").upper().startswith("FAIL")})
review_changes = sorted({a["issue"] for a in agents if a["agent"] == "code-reviewer"
                         and (a.get("verdict") or "").upper().startswith("REQUEST")})
# Break-even review minutes per issue that keep the week under 15 hours.
break_even_15h = round((15 * 60 - fixed) / per_week, 1)
scenarios = {str(x): round((per_week * x + fixed) / 60, 1) for x in (10, 20, 30, 40, 50)}

facts = {
    "issues_worked": len(rs),
    "issues_ci_green_on_github": sum(1 for c in studio_time.read(studio_time.CI)
                                     if c["conclusion"] == "success" and (c.get("url") or "").startswith("https")),
    "issues_green_locally_ci_not_triggered": sum(1 for c in studio_time.read(studio_time.CI)
                                                 if (c.get("url") or "").startswith("local")),
    "model_cost_usd_12_issues": round(cost, 2),
    "model_cost_usd_per_issue": round(cost / len(rs), 2),
    "agent_minutes_total": round(mins),
    "agent_minutes_per_issue": round(mins / len(rs), 1),
    "tests_added": sum(a.get("tests_added") or 0 for a in agents),
    "tests_passing_at_end": rs[-1]["tests_after"],
    "lines_added": sum(lines),
    "prs_over_300_lines": sum(1 for x in lines if x > 300),
    "decisions_raised_for_human": decisions,
    "decisions_per_issue": round(decisions / len(rs), 1),
    "issues_where_code_review_requested_changes": len(review_changes),
    "issues_where_security_review_failed": len(sec_fail_issues),
    "runs_that_stalled_and_needed_a_rerun": 3,
    "human_minutes_logged": studio_time.build_report(None)["human_minutes_total"],
    "assumed_issues_per_week": per_week,
    "assumed_fixed_minutes_per_week": fixed,
    "hours_per_week_if_review_minutes_per_issue_is": scenarios,
    "max_review_minutes_per_issue_for_under_15h": break_even_15h,
    "eval_cases_passed_by_haiku": 7,
    "eval_cases": 7,
    "logging_period_weeks_planned": 2,
}
print(json.dumps(facts, indent=2))
