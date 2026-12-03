# Incident: CI run 47231319783 failed on datazen123/cto-studio; root cause not yet triaged
Status: open
Impact: unknown. Presumed to block merges/deploys gated on the `ci` workflow for the affected branch. Which branch/PR and which downstream work is blocked is unknown.
Detected: 2026-12-03 (triage date). Failure time unknown. Source: CI run https://github.com/datazen123/cto-studio/actions/runs/47231319783 (URL constructed from repo and run ID; not verified by API). Triage was blocked: `gh api` calls and local test runs were denied in this session, so run status, jobs, and logs were not retrieved.
Evidence: unknown. No failing test name, log line, or step name was retrieved.
Likely cause: unknown. Workflow reviewed: `.github/workflows/ci.yml` (triggers on push to main and on pull_request). Two jobs could be the failure source: `api` (lint at line 22, `uv run ruff check . && uv run ruff format --check .`; tests at line 24, `uv run pytest -q` with `LLM_PROVIDER: fake`) and `web` (`npm test` at line 41, `npm run build` at line 42). The failing job, step, and commit SHA were not identified, so no commit SHA or file:line is attributed.
Confidence: low
Next step for a human: Someone with CI read access (repo maintainer) runs `gh api repos/datazen123/cto-studio/actions/runs/47231319783/jobs` and `gh run view 47231319783 --log-failed`, then records the failing job, step, and first error line here so this note can be updated with the head SHA and cause.
