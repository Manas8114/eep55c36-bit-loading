"""Rebuild the separate 0c5b study and capture an execution log."""
import os,subprocess,sys
from pathlib import Path
R=Path(__file__).resolve().parent
steps=['validate_dataset.py','run_experiment.py','make_artifacts.py','write_report.py','verify_outputs.py']
with (R/'execution.log').open('w',encoding='utf-8') as log:
 for script in steps:
  print(f'== {script} ==',flush=True); log.write(f'== {script} ==\n');log.flush()
  env=os.environ.copy();env['PYTHONDONTWRITEBYTECODE']='1'
  result=subprocess.run([sys.executable,str(R/script)],cwd=R,env=env,text=True,stdout=log,stderr=log)
  if result.returncode: raise SystemExit(f'{script} failed; see execution.log')
print('Experiment complete; see execution.log and FINAL_RESEARCH_REPORT.md')
