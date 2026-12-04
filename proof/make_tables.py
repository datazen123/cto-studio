#!/usr/bin/env python3
"""Build the measured tables for proof/REPORT.md from raw run data. Code computes every number.

  python3 proof/make_tables.py > proof/tables.md
"""

import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "studio" / "time"))
import studio_time  # noqa: E402


import re  # noqa: E402

ISSUE_TYPE = {2: "bug", 3: "bug", 4: "bug", 5: "feature", 6: "feature", 7: "feature", 8: "feature",
              9: "data source", 10: "data source", 11: "security", 12: "monitoring", 13: "refactor"}


def decisions(n: int) -> int:
    """Count bullets under a 'Needs human decision' / 'decide' heading in the agent's PR body."""
    p = ROOT / "proof" / "prs" / f"issue-{n}.md"
    if not p.exists():
        return 0
    count, inside = 0, False
    for line in p.read_text().splitlines():
        if line.startswith("#"):
            inside = bool(re.search(r"(?i)human|decision|decide", line))
            continue
        if inside and re.match(r"\s*[-*\d]+[.)]?\s+\S", line) and not re.search(r"(?i)^\s*[-*]\s*none", line):
            count += 1
    return count


def ci_result(n: int) -> str:
    rec = [c for c in studio_time.read(studio_time.CI) if c.get("issue") == n]
    return rec[-1]["conclusion"] if rec else "—"


def runs() -> list[dict]:
    return sorted((json.loads(p.read_text()) for p in (ROOT / "proof" / "runs").glob("issue-*.json")),
                  key=lambda r: r["issue"])


def evals() -> list[dict]:
    p = ROOT / "studio" / "evals" / "results.jsonl"
    return [json.loads(line) for line in p.read_text().splitlines() if line.strip()] if p.exists() else []


def main() -> None:
    rs = runs()
    rep = studio_time.build_report(None)
    agents = studio_time.read(studio_time.AGENTS)
    out = ["## Per issue (measured)", "",
           "| # | Type | $ | Agent min | Lines + | Tests added | Review loops | Sec. first pass | Decisions for human | CI |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    tot_cost = tot_s = tot_lines = tot_tests = tot_dec = 0
    big = []
    for r in rs:
        n = r["issue"]
        ag = [a for a in agents if a["issue"] == n]
        tests = sum(a.get("tests_added") or 0 for a in ag)
        reviews = sum(1 for a in ag if a["agent"] == "code-reviewer")
        sec = [a.get("verdict") for a in ag if a["agent"] == "security-reviewer"]
        lines = int(m.group(1)) if (m := re.search(r"(\d+) insertions", r["diffstat"])) else 0
        dec = decisions(n)
        ci = ci_result(n)
        tot_cost += r["cost_usd"]; tot_s += r["duration_s"]; tot_lines += lines; tot_tests += tests; tot_dec += dec
        if lines > 300:
            big.append(n)
        out.append(f"| {n} | {ISSUE_TYPE.get(n, '')} | {r['cost_usd']:.2f} | {r['duration_s'] / 60:.1f} | {lines} | {tests} | "
                   f"{reviews} | {sec[-1] if len(sec) == 1 else (sec[0] + ' → ' + sec[-1]) if sec else '—'} | {dec} | {ci} |")
    n_ = len(rs) or 1
    out += ["", f"**Totals:** {len(rs)} issues · **${tot_cost:.2f}** model cost · **{tot_s / 60:.0f} agent-minutes** · "
            f"{tot_lines:,} lines added · {tot_tests} tests added · {tot_dec} decisions raised for the human.",
            f"**Per issue:** ${tot_cost / n_:.2f} and {tot_s / 60 / n_:.1f} agent-minutes on average.",
            f"**Over the ~300-line small-PR rule:** {len(big)} of {len(rs)} (issues {', '.join('#' + str(b) for b in big)}).", ""]

    by_model = defaultdict(lambda: {"cost": 0.0, "in": 0, "out": 0, "cache_read": 0})
    for r in rs:
        for k, v in (r.get("model_usage") or {}).items():
            m = by_model[k]
            m["cost"] += v.get("costUSD", 0)
            m["in"] += v.get("inputTokens", 0) + v.get("cacheCreationInputTokens", 0)
            m["cache_read"] += v.get("cacheReadInputTokens", 0)
            m["out"] += v.get("outputTokens", 0)
    out += ["## Cost by model (all issues)", "", "| Model | $ | Input tok | Cache-read tok | Output tok |",
            "|---|---|---|---|---|"]
    for k, m in sorted(by_model.items(), key=lambda kv: -kv[1]["cost"]):
        out.append(f"| {k} | {m['cost']:.2f} | {m['in']:,} | {m['cache_read']:,} | {m['out']:,} |")

    ev = evals()
    if ev:
        out += ["", "## Agent evals (cheapest passing model chosen)", "",
                "| Case | Haiku | Sonnet | Opus | Chosen |", "|---|---|---|---|---|"]
        grid = defaultdict(dict)
        for e in ev:
            grid[e["case"]][e["model"]] = e
        for case, ms in grid.items():
            cells = []
            for m in ("haiku", "sonnet", "opus"):
                e = ms.get(m)
                cells.append(f"{'✅' if e['pass'] else '❌'} ${e['cost_usd']:.3f}, {e['seconds']:.0f}s" if e else "—")
            chosen = next((m for m in ("haiku", "sonnet", "opus") if ms.get(m, {}).get("pass")), "none passed")
            out.append(f"| {case} | {' | '.join(cells)} | **{chosen}** |")
    # Everything this proof spent on models, from Claude Code's own cost reports.
    att = [json.loads(x.read_text()) for x in (ROOT / "proof" / "runs" / "attempts").glob("*.json")]
    stress = json.loads((ROOT / "proof" / "stress" / "ci-failure" / "runs.json").read_text())
    rows = [
        ("Agent evals (all runs incl. re-runs)", sum(e["cost_usd"] for e in ev), len(ev)),
        ("12 issues, final runs", tot_cost, len(rs)),
        ("Failed / stalled issue attempts", sum(a.get("cost_usd") or 0 for a in att), len(att)),
        ("Stress test 3 (ops-watcher, 4 attempts)", sum(r["cost_usd"] for r in stress), len(stress)),
    ]
    out += ["", "## Total model spend of the proof (measured)", "", "| Item | Runs | $ |", "|---|---|---|"]
    out += [f"| {name} | {k} | {c:.2f} |" for name, c, k in rows]
    out.append(f"| **Total measured** | {sum(r[2] for r in rows)} | **{sum(r[1] for r in rows):.2f}** |")
    out.append("")
    out.append("Not measured: the orchestrating session that built the studio and ran this proof, and one research "
               "subagent (160,208 tokens). The issue #3 run interrupted by a container restart reported no cost.")
    print("\n".join(out))


if __name__ == "__main__":
    main()
