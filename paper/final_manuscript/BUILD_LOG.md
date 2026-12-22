# Final manuscript build and preparation log

## Evidence freeze

Manuscript-preparation version: 2026-12-20, after final independent audit. This workspace has no Git metadata (`git status` reports that the directory is not a repository), so file hashes are the change-trace record. No source dataset, frozen configuration, or experimental result was changed during manuscript preparation.

SHA-256 hashes captured before manuscript edits:

| Result artifact | SHA-256 |
|---|---|
| `experiments/final_research_study/runtime_benchmarks.csv` | `82D88624C249B5DE71FD7320B1E1C4FAB149DA94A7CB2B3AAF2E368D9D490DC2` |
| `experiments/final_research_study/algorithm_equivalence.csv` | `903E6BCD4C9D73DFE29CC89F2B4538C562857A1818BAC950CB9191177B0D323E` |
| `experiments/final_research_study/policy_frame_results.csv` | `47B508F55C9B4588DFBF835659B5583DBFBDA8EB0B3B7FC88A8CE20B23D5DB6D` |
| `experiments/final_research_study/calibration_results.csv` | `DED9A7ED498D69E6168F39EC4CCD996CFBE78EC8CAC515DED6B96C6CE5EBF614` |
| `experiments/final_research_study/statistical_analysis.json` | `48076B58478075711166BBA675E6E929995098925AEE038F1CF32C58F1358D20` |

## Runtime-summary correction

A direct source check found that earlier narrative summary factors (5.08x/6.69x/6.53x/7.19x) did not match the saved paired runtime rows. The manuscript now reports medians 4.97x/6.62x/6.24x/7.79x from 120 unique workloads per size, and range 0.08x-16.76x. The source CSV hash remains unchanged. The figure now plots one point per unique workload rather than duplicating the paired ratio across all four method rows. Details: `experiments/final_research_study/RUNTIME_SUMMARY_ERRATUM.md`.

## Manuscript changes

- Expanded the abstract with per-size setup-inclusive measured speed-ups and explicit dataset scope.
- Clarified scan and heap total complexity, setup inclusion, and exact-arithmetic versus tested floating-point behavior.
- Added the absolute maximum observed numerical excess, approximate budget, and explicit statement that the implementation retains its binary64 stopping rule without conservative outward rounding.
- Recorded available software, OS build, logical CPU count and processor-family string; noted the absent commercial CPU model name and that this metadata was not frozen with the CSV.
- Strengthened conclusion alignment with the claims register, without changing any experimental values.
- Converted the patent BibTeX record to a `@misc` form accepted by common BibTeX styles.
- Kept the non-overlapping bootstrap terminology and single-campaign/proxy limitations.

## Build attempt and status

Initial build status (superseded by the final build below): `latexmk` exited before processing the document because MiKTeX registry initialization was blocked and its Perl dependency was unavailable. After installing the missing `ltxcmds` package, direct `pdflatex` and BibTeX passes succeeded. No TeX Live or `tectonic` executable was found. The final document uses `IEEEtran`, not the earlier `article` class.

## Reference check

The manuscript's 12 used citation keys all resolve to bibliography entries; no undefined citation key was found. The Liu--Mathar conference page span was corrected to 654--658. The missing Bockelmann source used for the outage-aware prior-work statement was added with the official institutional paper URL and workshop metadata. Author/title/year/venue/DOI or persistent URL were checked against publisher, proceedings, institutional, or dataset records where available. Final bibliography rendering and layout were verified in the final build below.

## Final checks

- Runner environment: Python 3.13.15, NumPy 2.5.4, SciPy 1.18.1, Matplotlib 3.11.1, pytest 9.2.0 (the requirements file pins other versions). The current execution environment is Windows 11 build 26200, 24 logical CPUs, processor string Intel64 Family 6 Model 198 Stepping 2 (commercial model name unavailable). The runtime code performs one unmeasured warm-up call per method/workload then three `time.perf_counter` measurements, including setup; these were not frozen with the CSV metadata.
- Root suite: 538 passed; pytest emitted an unset `pytest-asyncio` loop-scope deprecation warning and a `pyreadline3` destructor warning after test completion.
- Final measured-study tests: 7 passed; same environment warnings.
- Saved study verification: PASS (counts, allocator agreement, brute-force oracle, figures, dashboard and report).
- Experimental source outputs remain frozen; no experiment was rerun for manuscript preparation.
- Figure/table source values were generated from saved study CSVs; four selected final-study figures exist as PDF and PNG. The IEEE manuscript PDF was compiled and its six pages visually inspected.
- Bibliographic metadata and source-to-claim fit were checked against publisher/proceedings/persistent records where available. This is a scoped reference check, not an exhaustive novelty search.


## Final IEEE PDF build and inspection

The manuscript now uses \documentclass[conference]{IEEEtran}, with Manas Sharma (University College Dublin) first and Inderjeet Singh Sukhmani (Trinity College Dublin) second. The earlier article-style draft is preserved as main_article_draft.tex.

The initial MiKTeX attempts exposed registry restrictions, a missing Perl dependency for latexmk, and a missing ltxcmds package. The missing user-level package was installed from MiKTeX's configured CTAN mirror. Direct pdflatex was then run with BibTeX and repeat passes, including a clean build in `build_clean/`. The final PDF was copied from that clean build to `main.pdf`.

Final output: 6 US-letter pages, 336,543 bytes. All 12 references appear in the rendered PDF; no unresolved citation/reference or overfull hbox warning remains. SHA-256: `0bd10be3aa825fae08fe95483f13c8941b6bae4f783dc67fb648d47139b92411`. Rendered all six pages to PNG and visually checked title/authors, abstract, equations, tables, figures, references, page edges, and pagination. The IEEE class notes two underfull vertical-box warnings; no visible clipping or broken content was found. The layout is IEEE conference style, not yet customized to a specific venue's final submission checklist.

latexmk itself remains unavailable because the MiKTeX Perl script engine is not installed; direct pdflatex plus BibTeX successfully built the final PDF. The project is not a Git repository, so the hash-based frozen-results record above is retained.
