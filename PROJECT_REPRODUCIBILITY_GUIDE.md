# Reproducibility guide

Run commands from the repository root. This directory has no Git metadata; manifests and saved outputs are the available provenance.

## Environment and tests

requirements.txt pins NumPy 2.5.3, Matplotlib 3.11.2, pytest 9.1.1 and declares SciPy >=1.11 and google-crc32c >=1.5. Frozen synthetic environment in results/final/environment.json: Python 3.14.3, Windows 11, AMD64 Family 23 Model 160, eight logical CPUs. Current audit tests ran on Windows Python 3.13; timings will differ.

    python -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install -r requirements.txt
    python -m pytest -q
    python _tie_check.py

## Synthetic runs

    python run_experiments.py --config configs/smoke.json
    python run_experiments.py --config configs/final.json
    python run_experiments.py --config configs/final.json --figures-only
    python run_improvements.py --large
    python run_improvements.py --oos
    python run_robust_experiments.py --cohort validation --cases 20
    python run_robust_experiments.py --cohort validation --cases 20 --tones 6 --bmax 4 --exact-small-benchmark --milp-benchmark
    python run_margin_calibration.py --cohort validation
    python run_crc_margin_calibration.py --cohort validation
    python run_simultaneous_margin_calibration.py --cohort validation
    python run_snr_envelope_calibration.py --cohort validation

Inspect each driver's --help and source before large or confirmatory runs. Test cohorts are reserved; do not tune after reading. final.json writes results/final; preserve it before rerunning if an immutable copy is needed. Frozen evidence is under results/frozen_synthetic_study_v1/v2.

## Measured data

For 0c53, verify data/measured/dichasus-0c53/PROVENANCE.md and CC BY 4.0 attribution:

    python run_measured_csi_probe.py
    python make_measured_figures.py

For the isolated 0c5b study:

    python experiments/real_calibration_0c5b/run_all.py

This validates source hash/CRC then rebuilds processed data, phases, result CSV/JSON, figures, HTML dashboard, report and execution.log. Expected final stage is PASS. Check phase totals 1,211, held-out rows 961, and recomputed summaries against heldout_frame_results.csv. The pipeline overwrites generated outputs in its experiment folder. Noise and energy remain proxies.

## Final recording-aware DICHASUS run

The independent study and outputs are isolated under `experiments/final_research_study/`. From the repository root:

    python experiments/final_research_study/run_all.py
    python experiments/final_research_study/run_all.py --stage validate
    python experiments/final_research_study/run_all.py --stage report
    python experiments/final_research_study/run_all.py --stage figures
    python experiments/final_research_study/run_all.py --stage verify
    python -m pytest experiments/final_research_study/tests -q
    python -m pytest -q

The full run validates and decodes all local 0c53?0c5c recordings; checksums, point counts, split, outputs, figures and dashboard are saved in that directory. It does not copy or alter source recordings. The eight spec-listed files 0c5d?0c64 are unavailable locally; official-source acquisition was blocked by DNS/network restrictions. The study has one campaign, uses antenna-0 CSI and SNR-derived proxy quantities, and does not establish physical RF-energy compliance. Test runs passed in Python 3.13; pytest emits a fixture-scope deprecation warning and the study-only invocation may show a Windows pyreadline cleanup warning after the passing result.

## Integrity and scope

`run_all.cmd` is present, but hardcodes a Python 3.13 path and does not include the final multi-recording study; use the explicit commands above for that study. 0c5b does not record processor/OS as fully as the frozen synthetic environment; add machine metadata to future runs. 0c53 raw data is duplicated; compare checksums before replacing. Reproduction does not upgrade evidence: synthetic intervals apply to the simulator; measured frames are dependent and do not establish population risk or physical transmitter energy.


## Portable verification and manuscript preparation

Use `run_research.cmd` from the repository root with Python on PATH. It checks dependencies, runs both test suites, then invokes read-only saved-output verification. To explicitly regenerate the final study and replace its generated output files, set `$env:RUN_FULL_STUDY='1'` before launching; raw recordings are read-only inputs. This new runner replaces neither the archival `run_all.cmd` nor its historical behavior.

The final IEEE PDF is available at `paper/final_manuscript/main.pdf`, compiled with direct pdflatex and BibTeX and visually inspected. `latexmk` could not run because Perl is unavailable; see `paper/final_manuscript/BUILD_LOG.md` for the successful direct build and exact commands.
