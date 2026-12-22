---
name: check-research
description: Verify all research invariants in one pass - 521 tests (489 shipped + 32 bmax-grid), 23 tie-check flags, 10 regenerable figures, doc-number consistency, frozen seed ranges, PDF staleness. Run after any change to src/, tests/, run_*.py, _tie_check.py or report/.
---

# check-research

Read-only verification of the project's invariants. Run from the repository
root, in order. A step that reports a mismatch is FAIL; staleness is WARN.

1. **Tests** - `python -m pytest -q` must report `521 passed` (521 = 489 shipped + 32 bmax-grid).
2. **Tie check** - `python _tie_check.py | tail -1` must report
   `TOTAL ISSUES: 23` (expected ±1-ulp float-vs-rational artifacts, not a bug).
3. **Figures** - `python run_experiments.py --config configs/final.json --figures-only`
   (regenerates all PNGs, ~10 s), then confirm `results/final/figures.json`
   has exactly 10 keys and all 10 `fig*.png` files exist.
4. **Doc-number consistency** - two regimes, both intentional: the *current*
   tooling docs (README.md, docs/interview_notes.md) quote `521`, while the
   *frozen shipped* docs (report/report.tex, report/report.txt,
   docs/progress.md history) quote `489`. `23` (tie-check flags) must be the
   same everywhere. Flag any number that is out of its regime.
5. **Seed contract** - `src/data.py` must still define
   `TEST_SEEDS = range(1000, 1030)` and `FRESH_SEEDS = range(2000, 2030)`.
6. **PDF staleness (WARN only)** - compare mtimes:
   `report/report.pdf` vs `report/report.tex`, `report/paper_ieee.pdf` vs
   `report/paper_ieee.tex`. If a PDF is older, say it needs a tectonic
   rebuild; do not fail the run.

End with one PASS/WARN/FAIL table, six rows. Make no file edits.
