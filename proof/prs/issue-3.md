## Fix: dimensional weight rounds to nearest, carriers round up

Closes #3

### Spec
`dim_weight_lb` in `sandbox-app/app/rating.py` used `round(raw)`, which rounds to nearest. It now returns `math.ceil(round(raw, 9))`, so dim weight rounds up to the next whole pound. The 9-decimal pre-round stops float noise from bumping exact multiples. `DIM_DIVISOR` and carrier pricing are unchanged. Size S.

### Tests added (6, in `sandbox-app/tests/test_core.py`)
Replaced the weak `>= 12` assertion.
- `test_dim_weight_rounds_up_example`: 12x12x13 gives 14 (failed before the fix)
- `test_dim_weight_rounds_up_just_above_half`: 12x12x12 gives 13 (failed before the fix)
- `test_billable_takes_rounded_up_dim`: gives 14 (failed before the fix)
- `test_dim_weight_exact_multiple_is_not_bumped`: 139 in³ gives 1 (guard)
- `test_dim_weight_exact_multiple_two`: gives 2 (guard)
- `test_dim_weight_float_dims_no_noise`: gives 10 (guard)

Full suite: 22 passed. Ruff check and format are clean.

### Review verdicts
**code-reviewer: APPROVE** (could not run `git diff` or pytest, so it read the files; I ran the suite and lint myself)
- [minor] `math.ceil(round(raw, 9))` drops any excess below 5e-10, so `dim_weight_lb(1, 1, 139.000000001)` returns 1, not 2. This needs dimensions to 0.001 in. Not changed; exact arithmetic (`Decimal` or integer ceil-division) would remove it.
- [minor] `test_dim_weight_float_dims_no_noise` may not hit the noise path if `10.0*10.0*13.9` is exactly 1390.0 in IEEE doubles. Not verified. Not changed.

### Security verdict
Not run. The diff is a pure function and its tests. It has no auth, data reads, ingest, LLM calls, logs or dependencies.

### Needs human decision
- Accept the two minor findings, or ask for exact arithmetic in a follow-up.
- The backlog file says `id: 2` and the GitHub issue is #3. Confirm that is intended.
- Human time to review: log with `studio_time.py log`.
