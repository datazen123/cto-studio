---
id: 2
type: bug
labels: [bug, rating]
---
# Dimensional weight is rounded to nearest, carriers round up

**Seen:** a 12×12×13 in box = 1,872 in³ / 139 = 13.47 lb. We report 13 lb; the carrier bills 14 lb. Audit totals under-state spend.

**Expected:** dim weight rounds **up** to the next whole pound (as the docstring already says).

**Acceptance**
- [ ] Test with the 12×12×13 example → 14
- [ ] Test an exact multiple (139 in³ → 1 lb, not 2)
