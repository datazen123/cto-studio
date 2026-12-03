#!/usr/bin/env python3
"""PR body = the agent's own PR text + measured numbers from the run record (computed here)."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
n = sys.argv[1]
body_file = ROOT / "proof" / "prs" / f"issue-{n}.md"
body = body_file.read_text() if body_file.exists() else "_Agent wrote no PR body._\n"
r = json.loads((ROOT / "proof" / "runs" / f"issue-{n}.json").read_text())
denials = len(r.get("permission_denials") or [])
print(body.rstrip())
print(f"""
---
### Measured by the proof runner
| Measure | Value |
|---|---|
| Model cost | ${r['cost_usd']:.2f} |
| Agent time | {r['duration_s'] / 60:.1f} min |
| Turns | {r['turns']} |
| Diff | {r['diffstat']} |
| Tests after | {r['tests_after']} |
| Refused tool calls (allowlist) | {denials} |

**Stacked PR** — base is `{r['base']}`. Merge in order.

**Your review time:** please log it, e.g. `python3 studio/time/studio_time.py log 8 review --issue {n}`

Closes #{n}

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_016PofLeuw7FGtkyfBfzxdrW""")
