# Final Independent Research Audit

**Audit date:** 20 December 2026  
**Scope:** source code, saved results, local measured-channel study, reproducibility artifacts, claims, and manuscript readiness.  
**Decision:** credible master's-level applied research chapter after advisor review; not ready to submit as a novelty-led journal paper or to claim a physical link-adaptation guarantee.

## Executive finding

The project makes two separable contributions. First, it replaces repeated linear scans of per-tone marginal costs with a binary min-heap while preserving the greedy ordering in exact arithmetic. Second, it extends evaluation from synthetic gains to 10 locally available recordings from one measured DICHASUS 0c5x campaign, retaining recording boundaries and comparing causal estimators and policy variants. The heap performance claim is supported by saved timings; the measured-channel results are useful evidence about within-campaign transfer, but the channel-derived energy is a proxy. The saved data do not establish transmit-power feasibility, packet error performance, or generalization to another campaign or deployment.

The most defensible research story is a reproducible engineering evaluation of a fast bit-loading implementation under measured-channel-derived uncertainty, including explicit failure to certify a useful risk target when the calibration sample is not independent enough. Novelty is incremental: the heap data structure is standard, and calibrated/robust allocation methods have prior art. The distinctive value is the integration, measurement-driven analysis, negative calibration result, and careful limits on what the evidence supports.

## Audit scope and procedure

Inspected allocator and shared-input code, estimator/calibration/robust modules, experiment runners, tests, final-study outputs, dataset manifests and hashes, manuscript sources, and the scoped literature review. Recomputed split-level counts and summaries from saved result tables, checked source-file hashes against the inventory, validated frame duplicate counts, reviewed risk and timing denominators, and independently compared scan/heap outcomes to an exact-rational oracle on constructed tie/boundary cases. This is a source-and-artifact audit, not an external laboratory replication. Direct retrieval from the dataset host was unavailable in the environment, and no independent campaign data were present.

## Findings and evidence

| Finding | Evidence | Assessment |
|---|---|---|
| Heap and scan agree on saved measured profiles | 50/50 equivalence profiles; 20 brute-force small cases, zero failures | Strong for tested inputs; not a universal proof of floating-point bit-for-bit identity |
| Measured runtime favors heap | Setup-included median speed-ups: N=64 4.97x; 256 6.62x; 512 6.24x; 1,024 7.79x | Supported on this machine and benchmark protocol; the saved report had stale aggregate values (5.08x/6.69x/6.53x/7.19x) that did not match runtime_benchmarks.csv; the corrected medians are the median of paired per-workload ratios. The CSV-based observed range is 0.08x-16.76x. Hardware metadata are incomplete, so do not generalize exact ratios |
| Local measured-channel coverage is partial | 5,627 frames from 10 files; source specification lists 18, with c5d-c64 absent; one campaign | Real measurements, but incomplete set and no campaign-level holdout |
| Risk estimates are proxy outcomes | 34 policies on the same 794 held-out scored frames; observed proxy violation rates 0.756%-4.912% | Descriptive within-campaign evidence, not physical risk guarantees |
| Dependence-aware calibration declines unsupported certification | One calibration recording/campaign; selector returns insufficient independent recordings | A sound and useful negative result; nominal frame-wise selection remains too optimistic under serial dependence |
| 0c5b demonstrates phase transfer difficulty | 1,211 records across staticB/move/staticC; plugin/empirical violations 0/80, 5/149, 9/732 | Shows observed phase-dependent transfer; limited independent units and proxy labels constrain inference |
| Floating-point boundary claims need qualification | Exact-rational oracle: 23/85 constructed boundary inputs differ from scan optimum by one bit; scan and heap agree with one another. Across allocators, exact rational checking found 24 tiny budget overruns, maximum absolute 4.6566e-11 at budget about 838,835 | The mathematical greedy rule is sound; strict binary64 feasibility for every boundary input is not established. Add conservative outward-rounded feasibility checks if strict numeric feasibility is required |
| Statistical wording needs correction | `block_boot_upper` samples non-overlapping chunks; one saved 0c5b JSON still labels its result “moving-block” | Current final report uses corrected “non-overlapping block bootstrap sensitivity.” Preserve and annotate the legacy JSON label; do not describe it as a moving-block bootstrap |
| Build reproducibility is incomplete | `run_all.cmd` exists but hardcodes a local Python path and omits the final measured study. MiKTeX compile attempt failed during registry setup with Access denied | Provide portable environment/lock details and a clean compile in a properly initialized TeX environment before submission |

## Understanding of method and limits

For each tone, the nominal greedy allocator repeatedly chooses the smallest next marginal energy cost, `(Gamma/g_i) 2^b_i`, until the budget or per-tone cap is reached. The scan recomputes/compares all N costs per bit increment; the heap stores current costs and updates the selected tone, reducing selection work to logarithmic heap operations. For exact arithmetic and the stated separable monotone marginal costs, both choose the same sequence under consistent tie-breaking. Floating-point comparisons at equal or nearly equal costs can change one-bit decisions and computed energy by tiny amounts, so report numerical tolerance and exact boundary policy.

The measured pipeline parses and validates local TFRecord files, keeps file/frame identity, estimates gains causally from prior CSI/SNR-derived noise proxies, and scores later frames. It uses antenna 0 for the single-vector allocator. The frozen energy budget is expressed in proxy units. The train/calibration/validation/test files are disjoint at the file level, but all belong to one campaign and frames within a file are dependent. Phase labels are approximate. There are no independent noise-only observations or physical transmission outcomes.

## Claim discipline and novelty

**Supported:** heap lowers measured runtime on the tested workload; allocation outcomes agree across tested profiles; measured-derived policies show different risk/yield behavior across held-out recordings/phases; current data are insufficient for a dependence-aware formal risk bound.

**Supported only with qualification:** exact greedy equivalence is a mathematical claim for exact arithmetic, not every binary64 input; runtime ratios apply to this benchmark/machine; the measured evaluation is recording/position transfer within one campaign; risk is energy-proxy exceedance, not device-level risk.

**Not supported:** “safe” physical bit loading, real transmit energy compliance, universal channel or campaign generalization, globally optimal joint risk/yield allocation, or a claim that the heap data structure itself is novel. The literature review is scoped, not systematic, and cannot prove absence of prior work.

A potential paper contribution is the audited end-to-end measured-channel evaluation and the finding that calibration abstention is preferable to a false guarantee when independent recording units are inadequate. This is appropriate for a master's dissertation/applied engineering evaluation after stronger data and protocol work; publication novelty remains unproven.

## Required work before external submission

1. Obtain and validate the missing recordings and at least one independent measurement campaign; preregister recording/campaign holdouts.
2. Replace proxy energy with a defensible link budget and validate against transmitted power, BER/PER, or another physical outcome.
3. Increase independent calibration units; report coverage/violation intervals at the recording level and specify an abstention policy. Optimize severity as well as violation frequency if severity is a stated objective.
4. Add conservative floating-point feasibility checks and randomized/property tests around ties and budget boundaries; define tie semantics.
5. Re-run the final pipeline from a clean environment with pinned exact dependencies, OS/CPU metadata, and a portable runner that includes the measured study.
6. Correct the stale bootstrap label in the legacy output or clearly version it; compile the manuscript and inspect all references, figures, and tables.
7. Complete a documented, multi-database literature search and compare the precise contribution against recent calibration and robust bit-loading work.
8. Obtain advisor review and replace simulated reviewer comments with actual expert feedback before treating review simulation as validation.

## Manuscript and reviewer simulation

A complete LaTeX draft, BibTeX file, selected figures/tables, abstract, contributions, methodology, related work, limitations, three simulated reviews, and response draft are under `paper/final_manuscript/`. Reviewer simulations are planning aids, not real peer review. The IEEE conference-style PDF was compiled with direct pdflatex and BibTeX after installing a missing package; all six pages were rendered and visually inspected. latexmk itself remains unavailable because Perl is missing. The final PDF is verified for this build, though target-venue requirements may differ.

## Runtime-summary correction (manuscript preparation)

The previous audit/register and generated `FINAL_RESEARCH_REPORT.md` reported 5.08x, 6.69x, 6.53x and 7.19x. Direct recomputation from `runtime_benchmarks.csv` showed these do not match the saved paired workload ratios. Taking the median of the 120 unique saved scan/heap workload ratios at each size gives 4.9708x, 6.6214x, 6.2358x and 7.7869x (rounded in the manuscript to 4.97x, 6.62x, 6.24x and 7.79x). The overall saved paired-ratio range is 0.0801x-16.7591x (rounded 0.08x-16.76x). The source CSV was unchanged. The earlier summary files are preserved as historical outputs and are superseded for manuscript claims by this source-based calculation; see `experiments/final_research_study/RUNTIME_SUMMARY_ERRATUM.md`. The report generator was corrected to calculate these statistics from saved timing rows for a future report build; the historical generated report was not overwritten.

## Final readiness verdict

**Research integrity:** acceptable with the caveats and traceability documented here.  
**Master's dissertation chapter:** suitable for advisor review with careful proxy/one-campaign framing; the six-page IEEE PDF has been built and inspected.  
**PhD application writing sample:** potentially useful as a methods/results chapter if limitations are prominent and the source/reproducibility package is clean.  
**Journal submission now:** not recommended. The main blockers are physical validation, independent campaigns/calibration units, broader novelty review, numerical boundary handling, and target-venue manuscript checks.
