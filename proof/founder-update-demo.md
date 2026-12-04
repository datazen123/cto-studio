## Week of 2026-12-04: AI agents finished 12 test tasks; human time is not yet measured

This is a trial on a synthetic test app, not a live product. No real customers are affected.

**Shipped**
- All 12 tasks passed automatic checks on GitHub.
- 143 new automated tests were added; 198 pass in total.
- The cheaper AI model passed all 7 of 7 quality checks.

**Risks / issues**
- **Heavy human review:** 45 decisions went to a person (3.8 per task).
- **Changes requested:** code review asked for changes on 9 of 12 tasks.
- **Security:** security review failed on 4 tasks. Each needs a fix before merging.
- **Change size:** 5 proposed changes went over 300 lines, our limit for small changes.
- **Stalls:** 3 runs stalled and had to be rerun.
- **Slipped:** we did not log any human review minutes (0). So we cannot yet say what this costs your team's time.

**Decisions needed from you**
- Approve a 2-week period to log human review minutes.

**By the numbers**
- Tasks: 12 worked, 12 passed checks
- Cost: $7.10 total, $0.59 per task
- Agent time: 65 minutes total, 5.5 per task
- Code added: 4,270 lines
- Decisions to humans: 45 (3.8 per task)

**Scenarios, not measurements.** These assume 12 tasks a week and a set amount of review time per task:
- 10 min per task: 8.5 hours a week
- 20 min: 10.5 hours
- 30 min: 12.5 hours
- 40 min: 14.5 hours
- 50 min: 16.5 hours

Staying under 15 hours a week requires no more than 42.5 review minutes per task. We have no measured review time yet, so treat these as planning guesses.
