#!/usr/bin/env bash
# Work backlog issues in order, each on a branch stacked on the previous one; push and open a PR.
# Usage: bash proof/run_all.sh <start-base-branch> <gh-issue>:<backlog-file> ...
set -uo pipefail
cd "$(dirname "$0")/.."
REPO=datazen123/cto-studio
PREFIX=claude/beautiful-gates-42syje-issue-
base="$1"; shift
for spec in "$@"; do
  n="${spec%%:*}"; f="${spec#*:}"; br="${PREFIX}$(printf %02d "$n")"
  echo "=== #$n $f on $br (base $base)"
  python3 proof/run_issue.py --issue "$n" --file "$f" --base "$base" --branch "$br" || echo "run reported error for #$n"
  # leftovers (ledger, run record, time data) belong with this issue's evidence
  git add -A && git commit -qm "proof: #$n run record and ledger

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_016PofLeuw7FGtkyfBfzxdrW" || true
  if [ "$(git rev-list --count "$base..HEAD")" -le 1 ]; then echo "no work committed for #$n; stopping"; exit 1; fi
  git push -q -u origin "$br" 2>&1 | tail -1
  python3 proof/pr_body.py "$n" > /tmp/pr_body_$n.md
  title=$(gh api "repos/$REPO/issues/$n" --jq .title)
  # Skill rule: a security FAIL blocks the PR. Open it as a draft so a human sees it is not mergeable.
  draft=false
  if grep -qiE 'security[^|]*\bFAIL\b' "proof/prs/issue-$n.md" 2>/dev/null; then draft=true; fi
  gh api "repos/$REPO/pulls" -f title="#$n: $title" -f head="$br" -f base="$base" -F draft=$draft -F body=@/tmp/pr_body_$n.md --jq '"PR \(.number) draft=\(.draft) \(.html_url)"'
  base="$br"
done
