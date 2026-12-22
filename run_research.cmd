@echo off
setlocal
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Python was not found on PATH. Activate a Python 3.10+ environment first.
  exit /b 1
)
python -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)"
if errorlevel 1 (
  echo [ERROR] Python 3.10 or later is required.
  exit /b 1
)
python --version
python -c "import numpy, scipy, matplotlib, pytest; print('numpy',numpy.__version__,'scipy',scipy.__version__,'matplotlib',matplotlib.__version__,'pytest',pytest.__version__)"
if errorlevel 1 (
  echo [ERROR] Required Python packages are missing. Install requirements.txt in the active environment.
  exit /b 1
)
if not exist "experiments\final_research_study\config.json" (
  echo [ERROR] Final-study config is missing from this project directory.
  exit /b 1
)
if not exist "experiments\final_research_study\runtime_benchmarks.csv" (
  echo [ERROR] Saved final-study runtime output is missing; read-only verification cannot run.
  exit /b 1
)

echo [1/3] Running project test suite...
python -m pytest --tb=no
if errorlevel 1 exit /b 1

echo [2/3] Running final measured-study tests...
python -m pytest experiments/final_research_study/tests -q
if errorlevel 1 exit /b 1

echo [3/3] Verifying saved final-study outputs (read-only)...
python experiments/final_research_study/run_all.py --stage verify
if errorlevel 1 exit /b 1

if /I "%RUN_FULL_STUDY%"=="1" (
  for %%F in (0c53 0c54 0c55 0c56 0c57 0c58 0c59 0c5a 0c5b 0c5c) do (
    if not exist "data\dichasus\dichasus-%%F.tfrecords" (
      echo [ERROR] Required local source file missing: data\dichasus\dichasus-%%F.tfrecords
      exit /b 1
    )
  )
  echo [NOTICE] Full study rerun requested; generated outputs under experiments/final_research_study may be replaced.
  python experiments/final_research_study/run_all.py --stage all
  if errorlevel 1 exit /b 1
) else (
  echo [INFO] Saved experimental outputs were not regenerated. Set RUN_FULL_STUDY=1 to opt in.
)

echo [SUCCESS] Tests and saved-output verification completed.
exit /b 0
