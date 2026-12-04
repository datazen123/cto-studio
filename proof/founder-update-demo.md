## Week of [date]: Agents worked 12 test tasks; reviews caught problems

**Shipped**
- No customer impact. This ran on a synthetic test app, not a live product.
- 12 small engineering tasks were worked. 9 passed GitHub's automatic checks.
- 198 tests pass at the end. 143 tests were added this week.

**Risks / issues**
- Security review failed on 4 of 12 tasks. These need fixes before any of them could ship.
- Code review asked for changes on 9 tasks.
- 5 changes went over our 300-line limit, which makes them harder for a human to review safely.
- 3 tasks pass on our machines, but GitHub's checks have not run on them yet.
- 3 runs stalled and had to be rerun.
- **Hours are scenarios, not measurements.** No human review minutes have been logged yet (0). The hours below are what-ifs.

**Decisions needed from you**
- Approve having a team member log review minutes, so we get real hours.
- Agree on who reviews the 45 decisions the agents raised for a human (3.8 per task).

**By the numbers**
- Tasks worked: 12. Passed GitHub checks: 9. Passed locally only: 3.
- Model cost: $7.10 total, $0.59 per task.
- Agent run time: 65 minutes total, 5.5 per task.
- Lines added: 4,270.
- Test cases passed by the smaller model: 7 of 7.
- Scenario, 12 tasks a week (assumed):
  - 10 review minutes per task: 8.5 hours
  - 50 review minutes per task: 16.5 hours
  - Stays under 15 hours if review is 42.5 minutes per task or less.
