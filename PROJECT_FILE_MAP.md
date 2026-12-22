# Project file map

The inspected root contains no .git directory. Generated output folders are summarized by family.

## Directory map

* src/: core allocators, synthetic data, metrics, reader and figures.
* tests/: pytest contract and regression tests.
* configs/: smoke.json and final.json.
* data/dichasus/: ten DICHASUS 0c53–0c5c raw TFRecords and manifest.
* data/measured/dichasus-0c53/: duplicate 0c53 file, spec and provenance.
* experiments/real_calibration/: desired measurement schema and protocol notes.
* experiments/real_calibration_0c5b/: isolated decode, analysis, results, figures and dashboard.
* results/final/: original synthetic study, environment and figures 1–11.
* results/robust/: CVaR/exact/MILP experiments.
* results/margin_calibration/, crc_margin_calibration/, simultaneous_margin_calibration/, snr_envelope_calibration/: synthetic calibration variants.
* results/measured_csi_0c53/: 0c53 proxy data.
* results/frozen_synthetic_study_v1/v2/: archival manifests, source snapshots and frozen outputs.
* docs/: model, progress, roadmap, literature, measured-data and project notes.
* report/: LaTeX/Markdown reports and interactive explainer.

## Important source and scripts

| File | Role, inputs and outputs |
|---|---|
| src/common.py | Shared input checks and Allocation result. |
| src/baseline.py | Reference NumPy scan greedy allocator. |
| src/modified.py | Heap allocator and Python list-scan ablation. |
| src/threshold.py | Separate vectorized threshold/bisection allocator. |
| src/data.py | Synthetic channel, pilot/noise and gain-estimator generator; seed families. |
| src/metrics.py | Energy, overspend, Wilson/t intervals and paired speed-up CI. |
| src/robust.py | Posterior scenarios, CVaR, greedy, exact small-case and MILP solvers. |
| src/tfrecord_minimal.py | Minimal TFRecord/protobuf reader used by 0c53 path. |
| src/figures.py | Synthetic figures from saved outputs and targeted diagnostic calculations. |
| _tie_check.py | Fraction oracle for flat-channel tie and floating boundary checks. |
| run_experiments.py | Config-driven synthetic comparison; writes raw/summary/validation, environment and figures. |
| run_improvements.py | Synthetic estimator, margin, threshold and timing extensions. |
| run_robust_experiments.py | Posterior-policy comparison and optional exact/MILP benchmark. |
| run_margin_calibration.py | Wilson-screened margin calibration and test/validation outputs. |
| run_crc_margin_calibration.py | CRC bounded-loss calibration. |
| run_simultaneous_margin_calibration.py | Bonferroni exact-binomial selection. |
| run_snr_envelope_calibration.py | Shared synthetic margin across noise/SNR strata. |
| run_measured_csi_probe.py | 0c53 ingest and proxy analysis. |
| make_measured_figures.py | Regenerates 0c53 figures from proxy CSV. |
| experiments/real_calibration_0c5b/tfrecord_reader.py | Separate CRC-checking 0c5b decoder. |
| experiments/real_calibration_0c5b/validate_dataset.py | Decode/hash/validate 0c5b; processed data and validation report. |
| experiments/real_calibration_0c5b/run_experiment.py | Chronology/phases/calibration/held-out/prediction/timing/statistics. |
| experiments/real_calibration_0c5b/make_artifacts.py | Seven PNG/PDF figure pairs and HTML dashboard. |
| experiments/real_calibration_0c5b/write_report.py | Markdown report writer. |
| experiments/real_calibration_0c5b/verify_outputs.py | Cross-check counts, summaries, agreement and artifacts. |
| experiments/real_calibration_0c5b/run_all.py | Sequential pipeline and execution log. |

## Tests and configs

tests/conftest.py provides fixtures; test_agreement.py checks scan/heap; test_allocation.py checks constraints/model; test_data_and_metrics.py checks generators/metrics; test_threshold_and_debias.py covers threshold and estimation regressions. configs/smoke.json is quick, configs/final.json is the submitted full study. pytest.ini controls discovery. requirements.txt lists NumPy, Matplotlib, pytest, SciPy and google-crc32c.

## Data, results and reports

data/dichasus/MANIFEST.TXT lists raw record names/sizes; individual specs are absent for most records. data/measured/dichasus-0c53/PROVENANCE.md and spec.json give exact 0c53 provenance. experiments/real_calibration/README.md and required_measurement_schema.json define a desired richer measurement schema, not actual pilot/noise observations.

The 0c5b folder contains validation JSON/MD, phase assignments, result CSVs, statistics, seven figures in PNG/PDF, dashboard and execution log. Key CSVs: heldout_frame_results.csv, policy_comparison.csv, runtime_benchmarks.csv, scaling_benchmarks.csv, budget_sweep.csv and channel_estimation_results.csv.

results/final contains raw_runs.csv, summary.csv, validation.csv, environment.json, figures.json and fig1–fig11. results/measured_csi_0c53 contains measured_proxy_raw.csv, measured_proxy_summary.csv and run_config.json. Calibration and robust result families contain per-case CSVs, summaries and configs. Frozen snapshots contain freeze notes/manifests and source snapshots.

docs/model_note.md and robust_loading.md describe methodology; docs/research_roadmap.md/literature_review.md are planning; docs/measured_csi_probe.md records 0c53; docs/progress.md is historical and can be stale. report/report.tex and paper_ieee.tex are LaTeX drafts; report/robust_loading_study.md is a draft; report/interactive_project_explainer.html is an explainer. README-referenced PDFs were not confirmed. docs/project_guide.html is a guide/dashboard. README contains stale run_all.cmd/environment/Git references.

## Figure index

| Figure | Question/source | Generation and limitation |
|---|---|---|
| 1 example | One synthetic N=64 allocation | src/figures.py; illustrative only. |
| 2 comparison | Synthetic runtime and speed-up | summary.csv; machine-specific. |
| 3 scaling | Runtime versus N | raw_runs.csv; finite tested sizes. |
| 4 budget stress | Heap/scan ratio by rho | summary.csv; tiny-budget gain not reliable. |
| 5 calibration stress | Estimated-g overspend | summary.csv; simulated true-g evaluator. |
| 6 margin/pilot sweep | Margin versus pilots/noise/estimator | Recomputed synthetic profiles. |
| 7 noise spectra | Colored-noise/gain error | Synthetic generator. |
| 8 threshold convergence | Bisection trajectory | Recomputed synthetic diagnostic. |
| 9 rate-energy | Scan/heap/threshold | Recomputed synthetic case; threshold distinct. |
| 10 rational ties | Run count versus exact tie flags | raw_runs plus _tie_check; flags not failures. |
| 11 operating region | Heap vs threshold N/rho and cap invariance | Recomputed synthetic timing; hardware-specific. |
| 0c53 figures | Allocation/runtime proxy counterpart | measured CSV + make_measured_figures.py; proxy energy. |
| 0c5b figures 1–7 | Allocation, timing, scaling, budget, prediction, risk/yield, phase shift | make_artifacts.py; single-trace proxy study. |

## Data flow

    configs -> run_experiments -> src/data -> scan/heap/threshold -> results/final CSV -> src/figures
    DICHASUS -> TFRecord reader -> 0c53 probe -> measured CSV -> measured figures
    DICHASUS -> 0c5b reader/validator -> run_experiment -> CSV/JSON -> figures/dashboard/report
    synthetic calibration runners -> calibration result families
    robust runner -> CVaR/exact/MILP result family

## Duplicated and stale functionality

src/tfrecord_minimal.py and the 0c5b reader overlap; eventually share tested decoder code. 0c53 appears twice; compare hashes before replacing either. Frozen snapshots are archival, not active code. README includes historical commands and claims that should be read with the newer final-study note. `run_all.cmd` is present but hardcodes a Python path and does not run the final multi-recording study. No Git history, CI workflow or lockfile was found.


## Independent final DICHASUS study

`experiments/final_research_study/` is the new isolated, reproducible multi-recording run. `run_all.py` is the orchestration entry point; `config.json` freezes the split, budget, calibration targets and stride; `dataset_loader.py` validates CRCs and yields CSI/metadata while preserving file/frame identity. The directory includes complete inventory/provenance, phase and split manifests, channel-estimation/calibration/adaptive-policy results, risk-yield summaries, timing/equivalence/robust spot checks, dependence statistics, report and dashboard. `figures/` contains seven PNG/PDF figure pairs. `tests/test_study.py` checks the new experiment contracts. Detailed literature and novelty positioning: `docs/final_literature_review.md`.

The official specification contains 18 records; only 0c53?0c5c (10 files) are local. The eight missing records were not substituted because official-source DNS/network access failed. All local recordings belong to one campaign. The final study chooses antenna 0 for comparison to the original scalar allocator, with reported-SNR-derived energy proxies; it does not measure physical RF energy.
