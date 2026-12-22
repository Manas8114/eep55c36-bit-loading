# Reproducibility instructions

Run commands from the repository root in PowerShell. Use Python 3.13 as the tested current environment; exact NumPy/SciPy/Matplotlib versions recorded for this run are 2.5.4/1.18.1/3.11.1. Install the repository dependencies in a dedicated virtual environment:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

The repository currently has no lockfile. The execution environment recorded during manuscript preparation is Windows 11 build 26200, 24 logical CPUs, and processor string Intel64 Family 6 Model 198 Stepping 2 (commercial CPU name unavailable). Runtime code performs one unmeasured warm-up invocation per method/workload, then three Python `time.perf_counter` measurements with setup included. Hardware identity was not frozen with the benchmark CSV, so ratios remain run-specific.

## Essential verification (does not rerun or overwrite study outputs)

```powershell
python -m pytest --tb=no
python -m pytest experiments/final_research_study/tests -q
python experiments/final_research_study/run_all.py --stage verify
```

Expected verified results at manuscript preparation: 538 root tests passed; 7 final-study tests passed; verify prints `PASS: saved counts, algorithm agreement, brute-force oracle, figures, dashboard and report`. Pytest emitted an asyncio loop-scope deprecation warning and a Windows pyreadline cleanup warning after success.

## Optional full experiment regeneration

`python experiments/final_research_study/run_all.py` rebuilds outputs and can overwrite generated CSV/JSON/figures/dashboard/report under `experiments/final_research_study/`. Do not run it for a manuscript-only edit. Keep raw source TFRecords and frozen configurations read-only. Other historical runners also overwrite their experiment result folders; inspect each runner and preserve outputs first. The portable `run_research.cmd` defaults to tests plus read-only saved-output verification; setting `RUN_FULL_STUDY=1` explicitly requests full study regeneration.

The paper's figure-generation helper reads saved CSVs and writes files in `paper/final_manuscript/`; it does not rerun experiments. From repository root:

```powershell
python paper/final_manuscript/generate_figures.py
```

## Manuscript compilation

The compiled IEEE PDF is paper/final_manuscript/main.pdf. The local installation has IEEEtran, BibTeX, and direct pdflatex. The latexmk wrapper is not usable because its Perl script engine is missing. From the manuscript folder, build into the existing clean build directory using:

    New-Item -ItemType Directory -Force build | Out-Null
    pdflatex -output-directory=build -interaction=nonstopmode -halt-on-error main.tex
    bibtex build/main
    pdflatex -output-directory=build -interaction=nonstopmode -halt-on-error main.tex
    pdflatex -output-directory=build -interaction=nonstopmode -halt-on-error main.tex

Inspect build/main.log and the rendered main.pdf before distributing edits. The checked final version has six US-letter pages, all 12 citations resolved, and no overfull hboxes. The IEEE class notes two underfull vertical boxes. For a different computer without IEEEtran installed, use a complete TeX Live/MiKTeX installation or upload the whole manuscript directory to Overleaf and select main.tex. The result is IEEE conference style, but venue-specific final checks still apply.
