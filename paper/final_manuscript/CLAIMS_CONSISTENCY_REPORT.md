# Claims consistency report

Final independent manuscript pass against `FINAL_RESEARCH_CLAIMS_REGISTER.md`, `FINAL_INDEPENDENT_RESEARCH_AUDIT.md`, saved final-study CSV/JSON outputs, and the 0c5b results.

| Manuscript claim | Source evidence | Verified | Required correction / scope |
|---|---|---:|---|
| Heap total work is O(N+B log N), scan is O(NB) | `src/modified.py`, `src/baseline.py`; model and complexity text in `main.tex` | Yes | Heap construction is explicitly included; measured timing also includes setup |
| Median paired workload ratios are 4.97x, 6.62x, 6.24x, 7.79x for 64/256/512/1024 | `runtime_benchmarks.csv`; `runtime_summary.csv` | Yes after correction | Median of paired per-workload ratios; setup included, three repetitions; earlier generated summary factors were stale (see runtime erratum) |
| 50/50 profiles agreed; 20 brute force cases had no failures | `algorithm_equivalence.csv`, `algorithm_validation.json` | Yes | Limited to tested cases; exact arithmetic proof separated from floating point |
| 23 of 85 constructed boundary inputs show one-bit scan/oracle differences | `_tie_check.py` and independent exact-rational audit documented in root audit | Yes | Not stated as representative random workload |
| 24 tiny strict-budget exceptions; maximum absolute excess 4.6566e-11 around budget 838,835 | Independent exact-rational audit documented in root audit | Yes | Manuscript now gives absolute and relative scale and states binary64 stopping rule is retained |
| 5,627 frames, 10 local of 18 listed recordings; one campaign | `dataset_inventory.csv`, `dataset_provenance.json`, `split_manifest.json` | Yes | Eight unavailable records and one campaign stated explicitly |
| 34 policies on 794 common held-out frames; 0.756%-4.912% proxy violations | `policy_frame_results.csv`, `risk_yield_frontier.csv` | Yes | Descriptive CSI/SNR proxy only; temporal dependence and one campaign stated |
| Dependence-aware calibration can abstain | calibration results and final study report | Yes | 16% fallback is not called certified safe |
| 0c5b phase violations are 0/80, 5/149, 9/732 | 0c5b saved phase/policy outputs and `main.tex` results | Yes | One recording, approximate phase boundaries; descriptive only |
| Selector does not directly optimize severity | final report and policy selection implementation | Yes | Manuscript says maximum bits subject to nominal violation-frequency screen; excess is reported, not optimized |
| Bootstrap samples non-overlapping blocks | `experiments/final_research_study/run_all.py::block_boot_upper` | Yes | Current manuscript uses “non-overlapping”; no “moving-block” claim |
| Proxy quantities establish physical transmitter energy or BER/PER | No such outcomes in source data | No | Explicitly disclaimed throughout |
| Literature establishes no prior work / heap novelty | Scoped search only; standard data structure | No | Novelty is limited and unproven; literature review scope disclosed |
| IEEE LaTeX PDF compiles and was inspected | main.tex, references.bib, build/main.log, main.pdf | Yes | Six US-letter pages; all citations resolved; inspected rendered pages. Venue-specific formatting review remains |

## Runtime summary discrepancy and resolution

The earlier audit/register and generated report factors (5.08x/6.69x/6.53x/7.19x) did not match `runtime_benchmarks.csv`. The manuscript now uses the median of paired per-workload ratios, 4.97x/6.62x/6.24x/7.79x, with paired-ratio range 0.08x-16.76x. Original CSV and historical generated report were preserved; report code now computes from saved rows for future regenerations. See `experiments/final_research_study/RUNTIME_SUMMARY_ERRATUM.md`.

## IEEE PDF validation

The final IEEEtran conference PDF was built with direct pdflatex, BibTeX, and repeat pdflatex passes after installing missing ltxcmds. The six rendered US-letter pages were visually inspected. The final log has no unresolved citations/references or overfull hboxes; the IEEE class reports two underfull vertical-box warnings. latexmk remains unavailable because Perl is missing, but direct compilation succeeded.

## Abstract/body/conclusion consistency

The abstract, results, discussion, limitations, and conclusion use the same measured workload speed-ups and retain one-campaign, proxy-only, dependent-frame, no-guarantee scope. The conclusion does not claim physical validation or campaign generalization. The manuscript's 0c53 and 0c5b probe values remain separate from the final multi-recording policy table. Simulated reviewer comments remain clearly labeled as simulations, not external reviews.

## Figures and tables

Four selected final-study figures are included as paired PDF/PNG exports. Figures derive from saved inventory, runtime, risk/yield, and 0c5b phase data. Existing source/dashboard images remain untouched. The manuscript figures are vector PDF exports with 300 dpi PNG companions; all six final rendered PDF pages were inspected for clipping, layout and labels.
