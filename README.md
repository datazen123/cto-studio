# CTO Studio

A Claude Code setup that lets one engineer run a product part-time, with AI agents doing most of the building, testing and reviewing. It's proven on a synthetic test product with measured numbers.

```
issue ─► planner ─► test-writer ─► implementer ─► code-reviewer ─► security-reviewer ─► PR ─► you merge
hooks: block secrets · refuse push to main · run tests after edits · log every action to studio/ledger.jsonl
```

## Results (12 backlog issues)

| | |
|---|---|
| Issues taken to a reviewed PR | **12 / 12**, all green on GitHub CI |
| Model cost | **$0.59 per issue** · 5.5 agent-minutes per issue |
| Tests added | 143 |
| Security review failed on the first pass | 4 / 12 (caught, fixed or blocked) |
| Your hours per week | **Not measured yet.** Under 15 h if review ≤ 42.5 min/issue at 12 issues/week |

→ [Proof report](proof/REPORT.md) · [Sightline rounds](proof/SIGHTLINE_ROUNDS.md) · [Founder summary](proof/FOUNDER_SUMMARY.md) · [Agent evals](studio/evals/README.md) · [Research and sources](docs/research.md)

## What's here

| Folder | What |
|---|---|
| [`studio/`](studio/README.md) | the plugin: 9 agents, 6 skills, 4 hooks, metric gate, 3 routines, time ledger, evals |
| [`sandbox-app/`](sandbox-app/README.md) | synthetic parcel-spend app (FastAPI, DuckDB→BigQuery, React, Gemini/Claude) + 12-issue backlog |
| [`proof/`](proof/) | runner, per-issue records, stress tests, report |

## Install into a repo (under 10 minutes)

You need Claude Code, Python 3.11+ and git.

**1. Copy the studio in (1 min)**
```bash
git clone https://github.com/datazen123/cto-studio /tmp/cto-studio
```
```bash
bash /tmp/cto-studio/studio/install.sh /path/to/your-repo
```
This adds `studio/`, `CLAUDE.md`, `STATUS.md`, `studio.config.json` and the plugin settings. It never overwrites your existing files.

**2. Fill in two files (5 min)**
- `CLAUDE.md`: one product paragraph, plus your test, lint and run commands.
- `studio.config.json`: set `"check"` to your fast lint+test command.

**3. Open Claude Code in the repo (1 min)**
Trust the folder, then check that `/plugin` lists **cto-studio** as enabled. For a one-off session: `claude --plugin-dir ./studio`.

**4. Ship your first issue (2 min to start)**
```text
/cto-studio:ship-a-feature 42
```

**5. Log your own time while you review**
```bash
python3 studio/time/studio_time.py start review --issue 42
```
```bash
python3 studio/time/studio_time.py stop
```

**Optional:** set up the 3 scheduled routines (nightly drafts, morning digest, weekly founder update) with [these prompts](studio/routines/README.md).

## Rules the studio enforces

1. Code computes every number; AI only explains.
2. Plan before editing; tests before code.
3. Small PRs; a human merges and deploys.
4. Never a black box: `STATUS.md` and the action ledger stay current.
5. Untrusted text (PDFs, emails) never reaches an LLM (large language model) as instructions.

## Safety notes

- **Synthetic data only** in this repo. Never put client data or secrets in it.
- **This repo is currently public.** Make it private: Settings → General → Danger Zone.
- Always-on "Claw" agents (OpenClaw and similar): use only sandboxed, with no client secrets. See [research §4](docs/research.md#4-claws--persistent-always-on-agents).
