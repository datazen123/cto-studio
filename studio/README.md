# Studio (Claude Code plugin)

```
studio/
├── .claude-plugin/plugin.json   plugin manifest
├── agents/      8 subagents, one narrow job each
├── skills/      5 workflows (/cto-studio:<name>)
├── hooks/       secret scan, branch guard, post-edit check, action ledger
├── routines/    3 scheduled tasks (nightly, morning, weekly)
├── time/        human time log + report (the evidence)
├── evals/       per-agent evals → model choice
├── templates/   CLAUDE.md, STATUS.md, studio.config.json
└── install.sh   copy into another repo
```

## Agents

| Agent | Job | Tools | Model* |
|---|---|---|---|
| planner | issue → spec + test list | read-only | see evals |
| test-writer | failing tests first | read, edit tests, run | sonnet |
| implementer | minimum code to pass | read, edit, run | sonnet |
| code-reviewer | correctness review | read-only + run tests | see evals |
| security-reviewer | secrets, auth, tenancy, prompt injection | read-only + run tests | see evals |
| data-source-connector | mapping file + validation | read, edit, run | see evals |
| ops-watcher | CI/logs → incident note | read, run, write notes | see evals |
| founder-explainer | plain-English updates | read, write notes | see evals |

\*Each agent uses the cheapest model that passed its eval. Results: [`evals/README.md`](evals/README.md).

## Hooks

| Hook | Event | Effect |
|---|---|---|
| `guard_git.py` | before Bash | refuses push to `main`, force-push, any merge |
| `scan_secrets.py` | before Bash `git commit` | blocks staged secrets and `.env` files |
| `post_edit_check.py` | after Edit/Write | runs `check` from `studio.config.json`; failures go back to the agent |
| `ledger.py` | after every tool, subagent stop, stop | one metadata line in `studio/ledger.jsonl` (no contents) |

Tests: `python3 -m unittest discover -s studio/tests`.

## Time ledger

```bash
python3 studio/time/studio_time.py start review --issue 7
```

```bash
python3 studio/time/studio_time.py stop
```

```bash
python3 studio/time/studio_time.py report --since 7d
```

Categories: `review`, `decide`, `fix-agent-mistake`, `talk-to-founder`, `other`. Assumptions used in the projection (issues per week, fixed meeting time, token prices) are in `time/assumptions.json` and are printed as assumptions in every report.
