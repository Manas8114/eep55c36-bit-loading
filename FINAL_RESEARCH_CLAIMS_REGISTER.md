# Final Research Claims Register

This register distinguishes claims supported by inspected artifacts from extrapolations that must not appear in an abstract or conclusion without new evidence.

| ID | Proposed claim | Evidence / location | Status and permitted wording |
|---|---|---|---|
| C1 | Heap selection reduces asymptotic selection work from O(N) per increment to O(log N) after O(N) setup | `src/modified.py`; `src/baseline.py`; `paper/final_manuscript/main.tex` algorithm section | Supported for stated implementation; include setup cost in measured runtime comparisons |
| C2 | Scan and heap agree on tested measured-derived profiles | `experiments/final_research_study/algorithm_equivalence.csv` (50 profiles); `algorithm_validation.json` (20 brute-force cases) | Supported for tested cases only; do not say bit-for-bit identical for every binary64 input |
| C3 | Median of paired per-workload scan/heap ratios is 4.97x/6.62x/6.24x/7.79x at N=64/256/512/1024 | `runtime_benchmarks.csv`, filtering to one scan row per paired workload; manuscript figure uses saved rows | Verified by recomputation; setup included, three repeats, machine-specific. Earlier 5.08x/6.69x/6.53x/7.19x in the report/register did not match this CSV and are superseded |
| C4 | Study analyzes 5,627 frames in 10 of 18 locally specified recordings | `dataset_inventory.csv`; `dataset_provenance.json`; `split_manifest.json` | Supported; explicitly state eight recordings are absent and campaign count is one |
| C5 | Risk/yield evaluation covers 34 policies and 794 common held-out scored frames | `policy_frame_results.csv`; `risk_yield_frontier.csv`; `policy_record_summary.csv` | Supported as descriptive proxy outcomes; don't interpret rows/frames as independent trials |
| C6 | Observed policy violation rate spans 0.756%-4.912% | `risk_yield_frontier.csv`; report table | Supported only for measured-derived proxy energy on selected frames and this within-campaign split |
| C7 | Dependence-aware calibration can return insufficient independent recordings | calibration output and final report; code in final study runner | Supported and important negative result; do not call fallback 16% certified safe |
| C8 | 0c5b phase results are 0/80 B, 5/149 movement, 9/732 C for plugin/empirical policies | `experiments/real_calibration_0c5b/` result CSV/JSON; manuscript phase table | Supported as observed counts; phases approximate and all from one recording/campaign, so not inferential guarantees |
| C9 | Exact rational oracle found 23 one-bit allocator differences on constructed boundary cases | `_tie_check.py`; independent Fraction comparison documented in audit | Supported for this boundary suite; explicitly describe as tie/boundary cases, not random representative data |
| C10 | Strict computed-budget feasibility has rare floating-point boundary exceptions | Independent exact-rational comparison documented in audit; `_tie_check.py` lists expected flags | Supported for tested inputs; maximum observed excess 4.6566e-11 at budget about 838835; do not imply practical physical overrun |
| C11 | Calibration control balances severity and violation frequency | Candidate selector/reporting implementation | **Not supported.** Report violation rate and mean excess separately; selector chiefly screens nominal frequency and chooses yield, not severity-optimal policy |
| C12 | Block bootstrap is moving-block bootstrap | `block_boot_upper` in final study runner; one legacy JSON string | **False for current implementation.** It uses non-overlapping blocks. Use corrected wording and disclose stale legacy label |
| C13 | Study generalizes to DICHASUS channels generally or unseen campaigns | One 0c5x campaign, 10 files | **Not supported.** Say within-campaign recording/position transfer only |
| C14 | Energy constraint guarantees physical power compliance or BER/PER | CSI/SNR-derived energy proxy; no transmission outcomes | **Not supported.** Call the measure a proxy and make no device-level safety claim |
| C15 | Heap/robust calibration is novel as an algorithm | Standard priority queue and existing robust/calibration literature | **Not supported.** Position contribution as integrated, measurement-based evaluation and calibration abstention evidence; novelty review is scoped |
| C16 | Three reviewers validated publication readiness | `reviewer_comments.md`, `reviewer_response.md` | **Not a real review.** Label all reviews as simulated editorial stress tests |
| C17 | Final IEEE manuscript PDF builds successfully | `paper/final_manuscript/main.tex`, BibTeX log and visually inspected `main.pdf` | **Verified.** Six-page IEEEtran conference-style PDF; all 12 references resolve. Target-venue checklist remains to be reviewed |

## Correction history

The prior register version repeated report summary factors that did not match the underlying paired runtime rows. The manuscript-preparation audit recomputed the medians directly from the saved CSV and corrected all current claims. The CSV and other experimental outputs were not altered; the stale generated report remains preserved and is accompanied by `experiments/final_research_study/RUNTIME_SUMMARY_ERRATUM.md`.

## Claim wording for abstract and conclusion

Recommended: “On 10 locally available recordings from one DICHASUS 0c5x campaign, the heap allocator reduced setup-included median runtime relative to the scan implementation (paired-ratio medians 4.97x, 6.62x, 6.24x, and 7.79x for 64, 256, 512, and 1,024 tones respectively), while measured-derived proxy risk varied across estimator/policy choices. Because frames are dependent and only one calibration recording/campaign is available, the dependence-aware procedure declined to certify a target risk level. These results establish within-campaign engineering evidence, not physical link-safety guarantees.”
