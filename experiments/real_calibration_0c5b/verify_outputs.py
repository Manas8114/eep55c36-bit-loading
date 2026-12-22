"""Independent consistency checks for the saved 0c5b result tables."""
import csv,json,hashlib,math
from pathlib import Path
R=Path(__file__).resolve().parent
def read(name):
 with (R/name).open(newline='',encoding='utf-8') as f:return list(csv.DictReader(f))
def main():
 d=json.loads((R/'dataset_validation.json').read_text()); ph=read('phase_segmentation.csv'); raw=read('heldout_frame_results.csv');summary=read('policy_comparison.csv');timing=read('runtime_benchmarks.csv');sweep=read('budget_sweep.csv')
 assert d['record_count']==1211 and d['valid_records']==1211 and not d['missing_or_malformed_records']
 assert sum(int(x['frames']) for x in ph)==1211
 assert [x['phase'] for x in ph]==['static_B','moving_B_to_C','static_C']
 assert len({x['frame'] for x in raw if x['method']=='plugin'})==961
 for s in summary:
  rr=[x for x in raw if x['phase']==s['phase'] and x['method']==s['method']]
  k=sum(int(x['violation']) for x in rr)
  assert len(rr)==int(s['frames']) and k==int(s['violations'])
  rate=k/len(rr)
  assert abs(rate-float(s['violation_rate']))<1e-12
  bits=sum(int(x['bits']) for x in rr)/len(rr)
  assert abs(bits-float(s['mean_bits']))<1e-8
 assert len(timing)==36 and all(int(x['scan_heap_agree'])==1 for x in timing)
 assert len(sweep)==216 and all(int(x['agreement'])==1 for x in sweep)
 for i in range(1,8):
  base=R/'figures'/f"figure_{i:02d}_{['channel_allocation','runtime_speedup','scaling','budget_sweep','prediction_error','risk_yield','phase_generalisation'][i-1]}"
  assert base.with_suffix('.png').exists() and base.with_suffix('.pdf').exists()
 assert (R/'results_dashboard.html').exists() and (R/'FINAL_RESEARCH_REPORT.md').exists()
 print('PASS: dataset counts, phase totals, row counts, policy summaries, scan/heap agreement, sweeps, figures, report, dashboard')
if __name__=='__main__':main()
