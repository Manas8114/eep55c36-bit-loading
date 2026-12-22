# Research direction and completion gates

## Current assessment

The repository is a strong, reproducible algorithm-engineering project and a useful starting point for graduate research. The split-cohort margin study now has encouraging synthetic evidence across nominal, colored-noise, and tap-mismatch conditions, but it is not yet a defensible publication: the margin search uses only 100 calibration cases, the validation cohorts contain 100 cases each, the margin-grid screening intervals are not simultaneous, and the posterior is approximate. Existing work already treats discrete rate selection under imperfect CSI (Wong and Evans, 2009; Aggarwal et al., 2012), so “bit loading under channel uncertainty” alone is not a novelty claim.

A suitable master's-scale research question is:

> Can a planning margin selected on synthetic calibration data meet a prespecified energy-violation target on independent channels, including channel/noise mismatch, while retaining more bits than a conservative fixed margin and competitive performance against posterior scenario-CVaR?

This reframes the work around *risk calibration and utility under misspecification*, rather than the existence of robust bit loading. It is a hypothesis to test, not a result. A PhD-scale extension could derive finite-sample risk guarantees, characterize dependence across tones, and validate on measured or hardware-generated channels.

## Evidence available now

- The code has paired synthetic methods, explicit posterior scenarios, fractional empirical upper-tail CVaR, a greedy allocator, a small branch-and-bound reference, and a SciPy/HiGHS MILP benchmark for the finite-scenario problem.
- A 20-case nominal validation run observed 19/20 true-channel budget violations for plug-in loading, 0/20 for both smooth-plus-5%-margin and CVaR-greedy. Mean bits were 177.7 for smooth-margin and 174.1 for CVaR-greedy. Zero events in 20 cases has a Wilson 95% upper limit of 16.1%, so it does not demonstrate a low failure probability.
- In a 20-case, 6-tone validation comparison, greedy CVaR matched the branch-and-bound finite-scenario optimum in mean bits (14.2). This only validates a small instance, not global performance.
- The 2-case MILP smoke run reported optimal status and zero MIP gap; this is a solver integration check, not scientific evidence.
- Added a split-cohort margin-calibration study: seeds 4000--4099 select from margins 0--50% using a 10% violation target and a 95% Wilson upper-bound screening rule; seeds 4100--4199 evaluate the selected policy. The selected margin was 8%.
- On the independent nominal validation cohort, the calibrated margin had 2/100 violations (95% Wilson CI 0.6--7.0%) and 186.7 mean bits. The fixed 5% margin had 13/100 (7.8--21.0%) and 189.0 bits; q=.99 scenario-CVaR had 2/100 (0.6--7.0%) and 185.7 bits.
- Applying the same 8% margin to independent stress runs gave 2/100 violations under 10 dB colored noise (203.7 mean bits; CVaR 2/100, 205.0 bits) and 2/100 with true tap decay 4 while calibration assumed 2 (188.3 bits; CVaR 3/100, 186.9 bits). Fixed 5% had 8/100 colored-noise and 16/100 tap-mismatch violations.
- The 26-margin search reuses its calibration cohort; its per-candidate Wilson bounds are screening statistics and are not simultaneous post-selection guarantees. The independent validation cohorts are the evidence for transfer. The independent validation sets contained 100 cases per condition; the frozen final test contained 1,000 per condition. This is stronger evidence for the stated synthetic generator, but it does not establish real-world reliability or deployment validity.
- The earlier frozen synthetic test (seeds 5000--5999, once per declared condition) found 29/1000 violations for calibrated margin (95% Wilson CI 2.0--4.1%), 169/1000 for fixed 5% (14.7--19.3%), and 55/1000 for CVaR (4.2--7.1%) nominally. Under 10 dB colored noise, the counts were 14/1000 (0.8--2.3%), 85/1000 (6.9--10.4%), and 57/1000 (4.4--7.3%). Under delay-decay mismatch, the counts were 25/1000 (1.7--3.7%), 165/1000 (14.3--18.9%), and 44/1000 (3.3--5.9%). The calibrated margin reduces observed violations across these conditions; its bit yield is lower than fixed 5%, higher than CVaR in nominal and mismatch settings, and lower than CVaR under colored noise.
- A second independent simultaneous-bound study used calibration seeds 11000--11099 and test seeds 12000--12999. It selected a 10% margin with zero calibration violations and a Bonferroni-adjusted exact upper risk bound of 6.7% across 51 candidates. Test violations were 11/1000 nominal (95% Wilson 0.6--2.0%), 4/1000 under 10 dB colored noise (0.2--1.0%), and 8/1000 under tap mismatch (0.4--1.6%). Compared with q=.99 scenario-CVaR the method had lower violation frequencies across all three tests, while trading 0.31, 2.83, and 0.28 mean bits, respectively.
- A separate CRC study selected a 6% margin; the fresh nominal test observed 121/1000 violations. CRC controls marginal expected risk over random calibration sets, not conditional risk for the particular calibration sample. This is a useful limitation finding, not evidence that the CRC theorem is false.
- No real measurement dataset has been analyzed. Synthetic test results establish evidence only for the declared simulator and policies, not deployment performance.

## Execution plan with decision gates

### Gate 1 — Freeze the mathematical problem

Specify whether the budget is an instantaneous per-frame energy cap or a long-run average; define the outage event and target probability; state the channel/noise observation model, pilot design, prior, and whether tones are dependent. Keep CVaR as one candidate risk criterion, not as a claimed chance guarantee. Correctly distinguish expectation of channel power from the ratio estimator: an unbiased numerator does not imply an unbiased random ratio.

**Status:** [`docs/model_note.md`](model_note.md) records the estimand and assumptions. The simultaneous-risk protocol was frozen and evaluated on its new 1,000-case test cohorts; advisor review remains outstanding.

### Gate 2 — Build a fair, independently calibrated benchmark

Compare plug-in, fixed margins chosen only on calibration data, posterior CVaR, and exact/MILP finite-scenario optimization. Separate method development, calibration, validation, and final test cases by independent channel seeds. Freeze posterior sample count, confidence level, stopping rules, and all hyperparameters before the final test. Report paired bit yield, violation rate with Wilson intervals, overspend distribution, and oracle gap. Size the final cohort to the intended confidence-interval width; do not treat 20 cases as a reliability study.

**Status:** the initial synthetic protocol is frozen and evaluated. The simultaneous calibration rule uses a familywise exact bound over 51 candidate margins and a separate fresh calibration/test split.

### Gate 3 — Test robustness and identify failure modes

Vary pilot count, SNR, channel delay profile, tone dependence, colored noise, and posterior misspecification. Use ablations to isolate posterior calibration, dependence assumptions, risk level, and the risk controller. Report all declared conditions, including failures. Do not select only favorable seeds or conditions.

**Status:** colored-noise, tap-mismatch, 4/20/100-pilot, and an evaluation-noise variance sweep are evaluated with 1,000-case synthetic tests for the single nominal margin. A second runner calibrates one shared margin across the declared noise-variance strata 0.1/0.2/0.3; its 1,000-case tests recorded 0/1000, 4/1000, and 8/1000 violations. Tone-dependence ablations and broader channel models remain.

### Gate 4 — Establish the actual contribution

The preliminary literature map now includes Liu and Mathar's OFDM bit loading under channel uncertainty, Wong and Evans on discrete ergodic resource allocation under imperfect CSI, Ait Saadia et al. on discrete bit loading under imperfect CSI and average-BER constraints, Aggarwal et al. on expected utility under CSI distributions, and conformal risk control. See [`docs/literature_review.md`](literature_review.md). Complete a systematic primary-source review of chance-constrained, distributionally robust, and Bayesian resource allocation, with a comparison table of objective, assumptions, guarantee, optimization method, and evaluation data.

**Status:** the initial comparison matrix exists, but database searches, citation chaining, inclusion/exclusion logs, and advisor review remain. Do not claim novelty until these steps are complete.

### Gate 5 — External validity, publication, and release

Use measured CSI only after verifying the exact dataset record, license, attribution, and appropriate train/test grouping. A specific candidate, DICHASUS `0c53`, is a 77.6 MB CC BY 4.0 recording at a static transmitter position; it is useful for a format/import prototype but not sufficient by itself for a generalization study. The DICHASUS `cf0x` data family documents CSI with 32 receive antennas and 1024 OFDM subcarriers. These records do not directly provide this project's pilot-noise likelihood or guarantee independent tones; a careful observation/noise model and limitation statement are required. Alternatively, collect a documented SDR dataset with repeatable pilots and held-out channel sessions. Then revise the manuscript, release immutable code/data/configs, and seek advisor coauthorship and venue feedback before submission.

**Deliverable:** reproducible paper package with raw outputs, environment, exact dataset provenance, limitations, and no unsupported hardware claims.

## Literature and data starting points

- Ian C. Wong and Brian L. Evans, “Optimal Resource Allocation in OFDMA Systems with Imperfect Channel Knowledge,” *IEEE Transactions on Communications*, 57(1), 232–241, 2009. [Author-hosted paper](https://users.ece.utexas.edu/~bevans/papers/2008/resourceAllocPartialCSI/OptDownlinkResAllocTransComm2008.pdf).
- Rohit Aggarwal, Mohamad Assaad, C. Emre Koksal, and Philip Schniter, “Joint Scheduling and Resource Allocation in the OFDMA Downlink: Utility Maximization under Imperfect Channel-State Information,” *IEEE Transactions on Signal Processing*, 60(2), 558–572, 2012. [arXiv record](https://arxiv.org/abs/1011.0027).
- [DICHASUS `0c53` DaRUS record](https://darus.uni-stuttgart.de/dataset.xhtml?persistentId=doi%3A10.18419%2FDARUS-2186) (77.6 MB; CC BY 4.0), [DICHASUS dataset collection](https://dichasus.inue.uni-stuttgart.de/), and [dataset CSI tutorial](https://dichasus.github.io/tutorials/tutorial/dissimilarity-metric-channelcharting/). Cite the exact record and inspect the file format before building an importer.

## Current decision

The project now has a substantial master's-level synthetic study. A familywise 95% exact-binomial calibration selected a 10% margin after observing 0/100 calibration violations; its simultaneous upper bound was 6.7%. On a new 1,000-case nominal test, violations were 11/1000 (95% Wilson CI 0.6--2.0%), versus 62/1000 for scenario-CVaR and 154/1000 for fixed 5%. The same selected margin had 4/1000 violations in colored noise and 8/1000 under tap mismatch, although the formal bound applies only to the nominal exchangeable distribution. CRC risk control also produced a useful contrast: its marginal guarantee did not condition on this realized calibration set, which recorded 121/1000 violations in the nominal test.

This supports a credible research accomplishment, not a 9.5/10 publication-readiness claim. Remaining work includes systematic related-work review, advisor feedback, external measured or hardware data, and dependence studies. Existing final cohorts must not be used to tune new policies.

## Independent replication and discovered shift boundary

A second independent simultaneous-bound calibration used 200 nominal calibration frames (seeds 14000--14199), 100 validation frames (14200--14299), and a fresh 1,000-frame test (16000--16999). It selected the same 10% margin (5/200 calibration violations; 8.0% familywise exact upper bound) and reproduced 11/1000 nominal test violations (Wilson 95% CI 0.6--2.0%). The observed 1.1% risk is evidence for repeatability under this simulator, not a population-wide guarantee.

The expanded tests included colored noise, tap mismatch, and their combination. Transfer risks were 0.9%, 1.0%, and 0.4%, respectively. More importantly, holding the nominal margin fixed while increasing evaluation noise variance from 0.1 to 0.3 yielded 97/1000 violations (9.7%; Wilson 95% CI 8.0--11.7%). Since the interval extends above the target and the environment differs from calibration, this is a concrete low-SNR transfer boundary. A publication should either calibrate separately by an observable SNR regime or define and evaluate a predeclared uncertainty envelope; the current evidence does not justify a general robust guarantee.

## Updated publication gate status

The synthetic study now has a second independent replicate, a measured risk-shift boundary, and an SNR-envelope calibration procedure with a fresh test. The envelope policy's 16% margin maintained observed risk below 1% at all three tested noise variances, with reduced bit yield. It still needs a systematic database search, full source-text review, independent/advisor methodological review, and a measured-channel or SDR evaluation with session-level splits before submission. The 77.6 MB DICHASUS `0c53` record is a feasible parser prototype, but it contains a static transmitter position and does not provide the pilot-noise labels needed to validate this estimator directly. Do not equate public CSI measurements with a matched validation dataset.
