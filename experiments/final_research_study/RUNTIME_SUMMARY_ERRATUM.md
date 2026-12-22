# Runtime summary erratum (preserved source outputs)

**Prepared:** 20 December 2026  
**Scope:** correction to the runtime summary wording in earlier audit/report text. No timing experiment was rerun and no CSV, source recording, frozen config, or historical generated report was overwritten.

## Discrepancy

Earlier summaries gave median speed-ups of 5.08x, 6.69x, 6.53x and 7.19x at N=64, 256, 512 and 1,024, with a workload range 0.11x-14.18x. Those figures did not reproduce from the saved `runtime_benchmarks.csv`.

Each benchmark workload has a paired ratio in `paired_scan_heap_speedup`, formed from scan and heap median runtime across three repeats. Each ratio is repeated across four method rows for a workload. There are 120 unique workloads per tone count; take one `numpy_scan` row per recording/frame/budget_scale/tones, then calculate the median within each tone count. This gives:

| Tones | Workloads | Median paired scan/heap ratio | Min | Max |
|---:|---:|---:|---:|---:|
| 64 | 120 | 4.9708x | 0.5034x | 16.7591x |
| 256 | 120 | 6.6214x | 0.3008x | 12.6389x |
| 512 | 120 | 6.2358x | 0.1881x | 12.9247x |
| 1,024 | 120 | 7.7869x | 0.0801x | 13.5884x |

Across all saved paired workload ratios, the range is 0.0801x-16.7591x. The manuscript rounds medians to 4.97x, 6.62x, 6.24x, 7.79x, and the range to 0.08x-16.76x. A ratio below 1 means the heap was slower for that workload.

## Correction applied

The manuscript, root claims register, independent audit, supervisor summary and project result register now use the CSV-derived values and define the aggregation as the median of paired per-workload ratios. The manuscript runtime figure already plots these values. `experiments/final_research_study/run_all.py`'s report-generation code now calculates and formats the summary from the saved runtime rows on future report builds.

The historical generated `FINAL_RESEARCH_REPORT.md` remains unchanged for traceability and still contains the stale summary; it must not be used for manuscript runtime numbers. No source result was changed. The relevant CSV SHA-256 remains `82D88624C249B5DE71FD7320B1E1C4FAB149DA94A7CB2B3AAF2E368D9D490DC2`.
