# Research notes (checked 2026-12-03)

**Read this first: verification status**

| Section | Status |
|---|---|
| 1. Claude Code features | VERIFIED. Pages read in full or in part (noted per row) |
| 2. Leader workflows | NOT VERIFIED. Primary sites were blocked in this session |
| 3. Measurement caveat | PARTLY. Numbers come from search summaries only, not from the pages |
| 4. "Claws" | NOT VERIFIED. Search summaries only |

The session could only reach `code.claude.com`. These hosts failed to resolve: `metr.org`, `arxiv.org`, `evals.alignment.org`, `simonwillison.net`, `theregister.com`, and the site that summarised the 2–10 PR talk. Items marked "search summary" were not read at the source.

---

## 1. Claude Code features

Docs index: https://code.claude.com/docs/llms.txt (shown in the page headers).

### 1.1 Subagents
Source: https://code.claude.com/docs/en/sub-agents (first 100,000 of 114,531 characters read)

- Files are Markdown with YAML frontmatter. Locations, highest priority first:

| Location | Scope |
|---|---|
| Managed settings | Organization |
| `--agents` CLI flag | One session |
| `.claude/agents/` | Project |
| `~/.claude/agents/` | All projects |
| Plugin `agents/` dir | Where plugin is on |

- Only `name` and `description` are required. `name` is unique, no `:`. Field names are camelCase and unknown fields are silently ignored.
- Other fields: `tools` (comma string or YAML list; inherits all if omitted), `disallowedTools`, `model`, `permissionMode`, `maxTurns`, `skills`, `mcpServers`, `hooks`, `memory`, `background`, `effort`, `isolation` (`worktree`), `color`, `initialPrompt`, `omitClaudeMd`, `autoCompactWindow`, `experimental`.
- `permissionMode`, `mcpServers` and `hooks` are ignored for plugin subagents.
- `model` accepts `sonnet`, `opus`, `haiku`, `fable`, a full model ID, or `inherit`.
- Model choice order, first match wins: (1) per-call `model` param from Claude (alias only); (2) the definition's `model`; (3) env `CLAUDE_CODE_SUBAGENT_MODEL`; (4) the main conversation's model. `CLAUDE_CODE_SUBAGENT_MODEL_FORCE=1` overrides 1 and 2.

Agent frontmatter example (copied from the page):
```markdown
---
name: code-improver
description: Scans files and suggests improvements for readability, performance, and best practices. Use after writing or modifying code.
tools: Read, Grep, Glob
model: sonnet
---

You are a code improvement specialist. For each issue you find, explain
the problem, show the current code, and provide an improved version.
```

### 1.2 Skills
Source: https://code.claude.com/docs/en/skills (first 100,000 of 112,372 characters read)

- A skill is a directory holding `SKILL.md`: YAML frontmatter (must start on line 1) then Markdown instructions.
- All fields optional; `description` recommended. Fields include `name`, `description`, `when_to_use`, `argument-hint`, `arguments`, `disable-model-invocation`, `user-invocable`, `allowed-tools`, `disallowed-tools`, `model`, `effort`, `context` (`fork`), `agent`, `hooks`, `paths`, `shell`, `metadata`, `license`, `compatibility`.
- Locations: `~/.claude/skills/<name>/SKILL.md` (personal), `.claude/skills/<name>/SKILL.md` (project), `<plugin>/skills/<name>/SKILL.md` (plugin, invoked as `/plugin-name:skill-name`).
- Claude.ai uploads and the Skills API accept only `name`, `description`, `license`, `compatibility`, `metadata`, `allowed-tools`.

```yaml
---
name: my-skill
description: What this skill does
disable-model-invocation: true
allowed-tools: Read Grep
---
Your skill instructions here...
```

### 1.3 Hooks
Source: https://code.claude.com/docs/en/hooks (first 100,000 of 299,787 characters read; PostToolUse decision fields were cut off)

- Events (34 listed): SessionStart, Setup, UserPromptSubmit, UserPromptExpansion, PreSkillShellCommand, PreToolUse, PermissionRequest, PermissionDenied, PostToolUse, PostToolUseFailure, PostToolBatch, Notification, MessageDisplay, SubagentStart, SubagentStop, TaskCreated, TaskCompleted, Stop, StopFailure, TeammateIdle, InstructionsLoaded, ConfigChange, CwdChanged, DirectoryAdded, FileChanged, WorktreeCreate, WorktreeRemove, PreCompact, PostCompact, PreModelSwitch, PostModelSwitch, Elicitation, ElicitationResult, SessionEnd.
- Structure is three levels: event, then matcher group, then handlers. Handler types: `command`, `http`, `mcp_tool`, `prompt`, `agent`. Default timeout 600 s for command, HTTP and MCP hooks.
- `matcher`: for tool events, the tool name. Omitted, `""` or `"*"` matches all. Plain names or `A|B` lists are exact. Any other character makes it a JavaScript regex.
- Stdin JSON (command hooks) common fields: `session_id`, `prompt_id`, `transcript_path`, `cwd`, `permission_mode`, `effort`, `hook_event_name`, plus `agent_id`/`agent_type` in subagents. PreToolUse adds `tool_name`, `tool_input`, `tool_use_id`. Stop/SubagentStop add `last_assistant_message`.
- Exit codes: 0 = success (stdout parsed as JSON if a single object). 2 = blocking error, stderr is the reason. Any other = non-blocking error.
- Exit 2 effects:

| Event | Exit 2 does |
|---|---|
| PreToolUse | Blocks the tool call |
| PostToolUse | Cannot undo; shows stderr to Claude |
| Stop | Stops Claude from stopping; it continues |
| SubagentStop | Stops the subagent from stopping |
| UserPromptSubmit | Blocks the prompt |
| TeammateIdle / TaskCreated / TaskCompleted | Keeps working / blocks creation / blocks completion |

- PreToolUse can instead return `hookSpecificOutput` with `permissionDecision` (`allow`, `deny`, `ask`, `defer`) and `permissionDecisionReason`.
- `${CLAUDE_PLUGIN_ROOT}` = plugin install dir; `${CLAUDE_PLUGIN_DATA}` = persistent data dir; `${CLAUDE_PROJECT_DIR}` = project root.

Settings format (copied):
```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash",
        "hooks": [
          { "type": "command", "if": "Bash(rm *)", "command": "${CLAUDE_PROJECT_DIR}/.claude/hooks/block-rm.sh", "args": [] }
        ]
      }
    ]
  }
}
```

Plugin `hooks/hooks.json` (copied; note the top-level `"hooks"` wrapper is required in a file):
```json
{
  "description": "Automatic code formatting",
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Write|Edit",
        "hooks": [
          { "type": "command", "command": "${CLAUDE_PLUGIN_ROOT}/scripts/format.sh", "args": [], "timeout": 30 }
        ]
      }
    ]
  }
}
```

### 1.4 Plugins
Sources: https://code.claude.com/docs/en/plugins-reference (read in full), https://code.claude.com/docs/en/plugin-marketplaces (read in full)

- Manifest: `.claude-plugin/plugin.json`. It is optional; without it, components load from default folders. Only `name` is required (kebab-case; names starting `claude-` or `anthropic-` are rejected by validation).
- Other fields: `displayName`, `version`, `description`, `author` {name, email, url}, `homepage`, `repository`, `license`, `keywords`, `skills`, `commands`, `agents`, `hooks`, `mcpServers`, `lspServers`, `outputStyles`, `userConfig`, `dependencies`, `engines`, `defaultEnabled`.
- Unknown top-level keys are stripped with a warning. Component paths must start with `./` and stay inside the plugin.
- Layout: everything except the manifest sits at the plugin root, not inside `.claude-plugin/`.

```text
deploy-tools/
├── .claude-plugin/plugin.json
├── skills/<name>/SKILL.md
├── commands/   agents/   hooks/hooks.json
├── .mcp.json   .lsp.json   bin/   scripts/
```
- Validate with `claude plugin validate ./my-plugin`.

Minimal valid plugin.json (derived from the "name is the only required key" rule; the docs' own example is longer):
```json
{ "name": "my-first-plugin", "version": "0.1.0", "description": "Short description" }
```

marketplace.json at `.claude-plugin/marketplace.json` (copied; requires `name`, `owner`, `plugins`; each plugin needs `name` and `source`):
```json
{
  "name": "my-marketplace",
  "description": "Plugins for my team",
  "owner": { "name": "Your Name" },
  "plugins": [
    { "name": "my-first-plugin", "source": "./plugins/my-first-plugin", "description": "A greeting plugin to learn the basics" }
  ]
}
```
- Other sources: `github` {repo}, `git-subdir` {url, path}, `url`, `archive`, `npm`, `command`.
- Commands: shell `claude plugin marketplace add ./my-marketplace` or `<owner>/<repo>`, then `claude plugin install my-first-plugin@my-marketplace`. In a session: `/plugin marketplace add ...` and `/plugin install my-first-plugin@my-marketplace` (opens the details panel). Reload edits with `/reload-plugins`.
- Keep the entry `name` equal to the manifest `name`.

### 1.5 Agent teams
Source: https://code.claude.com/docs/en/agent-teams (read in full)

- Experimental, off by default. Enable with env `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1` (or in settings.json `env`).
- One session is the lead; teammates are separate sessions with their own context and a shared task list and mailbox. Start by asking in plain language ("Spawn three teammates...").
- Display: in-process (any terminal) or split panes (tmux or iTerm2). Setting `teammateMode`: `auto`, `tmux`, `iterm2`; per session `claude --teammate-mode auto`.
- Limits: one team per session, no nested teams, no resume of in-process teammates, higher token cost. Docs suggest starting with 3–5 teammates.
- Teammates can reuse subagent definitions; hooks `TeammateIdle`, `TaskCreated`, `TaskCompleted` accept exit code 2 as a quality gate.

### 1.6 Scheduled tasks (formerly "routines")
Source: https://code.claude.com/docs/en/web-scheduled-tasks (saved output read from the start through usage limits; research preview)

- Cloud scheduled tasks run on Anthropic-managed infrastructure even when your laptop is closed. Plans: Pro, Max, Ultra, Team, Enterprise. Triggers: schedule, API, GitHub event.
- Web steps: go to https://claude.ai/code/routines, click New task, name it and write a self-contained prompt, pick Schedule trigger, choose repositories and a cloud environment, choose model and effort, remove unneeded connectors, click Create. "Run now" starts one at once.
- CLI: run `/schedule` (alias `/routines`), e.g. `/schedule daily PR review at 9am` or `/schedule in 2 weeks, open a cleanup PR that removes the feature flag`. `/schedule update` edits a task.
- Cron: custom intervals via the Custom option or `/schedule update`, e.g. `0 */2 * * *`. A five-field expression is read in UTC; prefix `CRON_TZ=<zone>` to use another zone.
- Minimum interval is one hour (more frequent expressions are rejected). Scheduling exactly on the hour may start minutes late; the docs suggest e.g. 9:07.
- Limits: 100 scheduled runs per hour per account; Run now plus API fires 30 per hour per task. Runs also count against subscription usage.
- Related options: https://code.claude.com/docs/en/scheduled-tasks (`/loop`, current CLI session only) and desktop scheduled tasks (local machine). Not read.

### 1.7 Permission modes
Source: https://code.claude.com/docs/en/permission-modes (first 100,000 of 122,585 characters read)

| Value | Label | Runs without asking |
|---|---|---|
| `default` (alias `manual`) | Manual | Reads only; prompts for edits, shell, network |
| `acceptEdits` | Accept edits | Reads, file edits, common filesystem commands |
| `plan` | Plan | Reads; edits blocked until a plan is approved |
| `auto` | Auto | Everything, with a background classifier blocking risky actions |
| `dontAsk` | (not in cycle) | Pre-approved tools only; all else denied |
| `bypassPermissions` | Bypass | Everything; use only in isolated containers or VMs |

- Switch with Shift+Tab, `claude --permission-mode plan`, or `permissions.defaultMode` in settings. Deny rules apply in every mode. `auto` and `bypassPermissions` in project settings have no effect; use user or managed settings.

### 1.8 Git worktrees for parallel agents
Source: https://code.claude.com/docs/en/common-workflows (section "Run parallel sessions with worktrees"); detail page https://code.claude.com/docs/en/worktrees.md not read

- `claude --worktree feature-auth` starts a session in its own checkout and branch. Run the same with another name in a second terminal for a parallel session. Needs at least one commit.
- Subagents can use `isolation: worktree` in their frontmatter (see 1.1).
- Cleanup and `.worktreeinclude` details: not verified (page not read).

---

## 2. How technical leaders run agent workflows

**Status: NOT VERIFIED.** I could not read any primary source.

### 2.1 The CTO talk about shipping 2–10 PRs a week
- A search summary says the CTO and co-founder of a browser maker ships about 2–10 pull requests (PRs) a week despite 15+ recurring meetings and seven direct reports, using an "overnight loop" (gather context, refine prompt, let agents run for hours), a prototype branch shipped to staff only, and requests for reviewer-friendly PRs with green CI. Source seen: https://openclawdatabase.com/news/videos/2026-08-20-cto-overnight-agent-loop/ (a secondary summary; page unreachable).
- The summary also says his agent-written code caused severity incidents. Not confirmed.
- The AI-reviewer, `agents.md` hygiene, tests-first and small-PR claims were NOT found in any source. Do not attribute them to him.
- The original post or talk was not found. Please supply its link.
- Vendor case study on an AI reviewer (search summary only; vendor-claimed figures such as 2,000 reviewed PRs and 95% positive feedback): https://graphite.com/customer/the-browser-company-reviewer

### 2.2 Other candidate sources (none read)

| Practice | Who | Link | Status |
|---|---|---|---|
| Delivery gains depend on small batches, fast feedback, strong tests; AI "amplifies" existing practice | DevOps Research and Assessment (DORA) 2025 report | https://dora.dev/dora-report-2025/ | Search summary only |
| Same report, ~5,000 respondents, ~90% use AI at work | Google blog | https://blog.google/technology/developers/dora-report-2025/ | Search summary only |
| "How Anthropic teams use Claude Code" | Anthropic | not found | Not verified; no URL located |
| "Claws" write-up by a practitioner | Simon Willison | https://simonwillison.net/2026/Feb/21/claws/ | Page unreachable |
| Software factories and code review | Pragmatic Engineer newsletter | https://newsletter.pragmaticengineer.com/p/software-factories-and-code-reviews | Title seen in search; not read |
| Agentic code review | O'Reilly Radar | https://oreilly.com/radar/agentic-code-review/ | Title seen in search; not read |

Practices you listed (evening planning, tests first, small PRs, AI review, feature flags) have no verified source above. The Claude Code docs themselves (section 1.6) advise that scheduled prompts be explicit about success criteria.

---

## 3. Measurement caveat

**Status: numbers from search summaries; pages not read.**

| Item | Figure | Link |
|---|---|---|
| METR randomized controlled trial, published 2025-07-10 | 16 experienced open-source developers, 246 tasks (avg ~2.0 h), tasks randomly allowed or forbidden AI; main tool Cursor Pro | https://metr.org/blog/2025-07-10-early-2025-ai-experienced-os-dev-study/ and https://arxiv.org/abs/2507.09089 |
| Measured result | Allowing AI made tasks 19% slower | same |
| Forecast before | Developers expected 24% faster | same |
| Belief after | Developers believed they were 20% faster | same |
| Authors | Joel Becker, Nate Rush, Beth Barnes, David Rein | same |
| METR 2026-02-24 update | Newly recruited developers: 4% slowdown, interval -15% to +9%; METR says selection effects are severe, the estimate is likely a lower bound, and a poor proxy; design being changed | https://metr.org/blog/2026-02-24-uplift-update/ |

- Unconfirmed: a secondary account gave 57 developers, 800+ tasks, -18% for returning and -4% for new developers. METR's own page was not read; treat these as unverified.
- Median hours saved per week ("median 10 hours, IQR 5–20"): the search found NO source for this. Related figures seen, none a median with IQR: 68% of developers saving over 10 hours a week (2025) falling to 26% (2026) in a developer-experience survey (https://www.atlassian.com/blog/developer/developer-experience-report-2025, https://infoq.com/news/2026/10/atlassian-devex-2026); an average of 3.6 hours a week from 58,330 developers (https://getdx.com/uploads/ai-assisted-engineering-q4-impact-report.pdf); an average of 13 hours (https://www.bairesdev.com/press/dev-barometer-ai-saves-full-workday-on-coding/). All are search summaries. Do not quote "median 10, IQR 5–20" until the original is found.

---

## 4. "Claws" — persistent always-on agents

**Status: NOT VERIFIED (search summaries; no page read).**

### 4.1 What they are
- Karpathy's comments, dated 2026-02-21 per a search summary of https://simonwillison.net/2026/Feb/21/claws/: Claws are a layer on top of LLM (large language model) agents adding orchestration, scheduling, context, tool calls and persistence, running on personal hardware. He was "a bit sus'd" to run OpenClaw (~400K lines of code) but liked the concept, and praised NanoClaw (~4,000 lines, runs in containers). Exact quotes and tweet link not verified.
- NanoClaw runs agents in containers and has a small core: https://www.theregister.com/2026/03/01/nanoclaw_container_openclaw/ (page unreachable; search summary only).

### 4.2 Reported incidents (all secondary; figures vary by source)
- CVE (common vulnerabilities and exposures) CVE-2026-25253: one-click remote code execution via token theft, CVSS (Common Vulnerability Scoring System) 8.8, fixed in 2026.2.26. Others reported: CVE-2026-24763 (Docker command injection), CVE-2026-25157 (SSH command injection), CVE-2026-28458 (browser relay auth bypass). Sources: https://adversa.ai/blog/openclaw-security-101-vulnerabilities-hardening-2026/ ; advisory https://dev.to/cverports/ghsa-3vvq-q2qc-7rmp-ghsa-3vvq-q2qc-7rmp-remote-code-execution-via-missing-integrity-check-in-f53
- Malicious skills: "ClawHavoc" campaign; an audit of 2,857 skills found 341 malicious (335 from one operation), later counts 824+ and 1,184. Payload was a macOS password-stealing malware. https://gbhackers.com/clawhavoc-infects-openclaws-clawhub/ ; https://tomshardware.com/tech-industry/cyber-security/malicious-moltbot-skill-targets-crypto-users-on-clawhub
- Exposed instances: 135,000+ public instances, 50,000+ exploitable (one scanner); 30,000+ (another). https://www.scworld.com/brief/reports-shed-light-on-more-openclaw-vulnerabilities
- Hijack of local instances by malicious websites ("ClawJacked"): same Adversa link.

### 4.3 Risk table

| Risk | Evidence link (secondary) | Mitigation |
|---|---|---|
| Remote code execution through gateway token theft | https://adversa.ai/blog/openclaw-security-101-vulnerabilities-hardening-2026/ | Patch to a fixed version; do not expose the gateway to the internet |
| Malicious third-party skills steal credentials | https://gbhackers.com/clawhavoc-infects-openclaws-clawhub/ | Install no marketplace skills; write or review your own |
| Instances exposed on the public internet | https://www.scworld.com/brief/reports-shed-light-on-more-openclaw-vulnerabilities | Bind to localhost or a private network; firewall |
| Large codebase, hard to audit | Karpathy summary above | Prefer a small core such as NanoClaw (unverified) |
| Agent reaches host files and secrets | NanoClaw container claim (unverified) | Run in a container or VM with no host mounts |
| Prompt injection from messages or web pages (general risk, no source read) | not verified | Least-privilege tools; no client data in reach |

### 4.4 Conclusion for client work
- Not verified as safe. Recommend only if it runs sandboxed (container or throwaway VM, no host mounts, egress limited to an allowlist) with NO client secrets, client data or production credentials inside.
- Without that, do not use it with client data. Re-check each cited incident at its original source first.
