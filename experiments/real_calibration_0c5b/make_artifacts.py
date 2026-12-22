"""Generate seven data-bound PNG/PDF figures and interactive HTML from saved outputs."""
import csv,json,statistics
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from run_experiment import ROOT,REPO,DATA,GAP,BMAX,N,W,allocate_heap,gain_estimate,true_gain
from validate_dataset import parse_tensor
from tfrecord_reader import iter_records

OUT=ROOT/'figures';OUT.mkdir(exist_ok=True)
BLUE='#2f75d6';ORANGE='#ef6533';GREEN='#159a77';PHASES=['static_B','moving_B_to_C','static_C']; METHODS=['plugin','fixed_5pct','fixed_16pct','empirical_calibrated']; COLORS=[BLUE,ORANGE,GREEN,'#7761a8']
def read(name):
    with (ROOT/name).open(newline='',encoding='utf-8') as f:return list(csv.DictReader(f))
def save(fig,name):
    fig.tight_layout();fig.savefig(OUT/(name+'.png'),dpi=200,bbox_inches='tight');fig.savefig(OUT/(name+'.pdf'),bbox_inches='tight');plt.close(fig)
def main():
    summaries=read('policy_comparison.csv');timing=read('runtime_benchmarks.csv');sweep=read('budget_sweep.csv');errors=read('channel_estimation_results.csv'); assignments=read('phase_assignments.csv')
    config=json.loads((ROOT/'experiment_config.json').read_text()); margin=float(config['selected_empirical_margin'])
    # Figure 1: profile and actual allocations on representative held-out phase frames.
    records=list(iter_records(DATA)); H=[]
    for r in records: 
        c=parse_tensor(r['csi']);H.append((c[0,:,0]+1j*c[0,:,1]).astype(np.complex64))
    H=np.stack(H); order=np.argsort([float(r['time_s']) for r in assignments],kind='stable');H=H[order]
    fig,ax=plt.subplots(3,1,figsize=(11,9),sharex=True)
    rep={p: int(np.median([int(r['sorted_frame']) for r in assignments if r['phase']==p])) for p in PHASES}
    for k,p in enumerate(PHASES):
        t=rep[p];gh=gain_estimate(H,[{'noise_proxy':float(r['noise_proxy'])} for r in assignments],t)
        nv=float(assignments[t]['noise_proxy']);gt=np.maximum(np.abs(H[t])**2/max(nv,1e-12),1e-12)
        ax[k].plot(10*np.log10(gt),color='#222222',lw=1,label='Measured CSI gain proxy')
        for name,m,c in [('Plug-in',0,BLUE),('Fixed 5%',.05,ORANGE),('Empirical',margin,GREEN)]:
            bits=allocate_heap(gh,float(config['energy_budget_proxy'])*(1-m),GAP,BMAX).bits
            ax[k].step(np.arange(N),bits,where='mid',color=c,lw=1,label=f'{name} bits')
        ax[k].set_ylabel('Gain proxy (dB) / bits');ax[k].set_title(f'{p}, sorted frame {t} (one antenna; proxy)');ax[k].legend(ncol=4,fontsize=8)
    ax[-1].set_xlabel('Subcarrier index (1,024 tones)');save(fig,'figure_01_channel_allocation')
    # Figure 2: runtime by phase and speed ratio across sampled measured profiles.
    fig,ax=plt.subplots(1,2,figsize=(11,4.5))
    for j,p in enumerate(PHASES):
        r=[x for x in timing if x['phase']==p]; x=np.full(len(r),j)+np.linspace(-.12,.12,len(r))
        ax[0].scatter(x,[float(z['scan_median_ms']) for z in r],color=BLUE,label='NumPy scan' if j==0 else None)
        ax[0].scatter(x,[float(z['heap_median_ms']) for z in r],color=ORANGE,label='Heap' if j==0 else None)
        ax[1].scatter(np.full(len(r),j)+np.linspace(-.12,.12,len(r)),[float(z['paired_speedup_median']) for z in r],color=GREEN)
    ax[0].set_yscale('log');ax[0].set_ylabel('Median runtime (ms, log scale)');ax[0].legend();ax[1].axhline(1,color='#777',ls='--');ax[1].set_ylabel('Paired speed-up');
    for a in ax:a.set_xticks(range(3),PHASES);a.tick_params(axis='x',rotation=15)
    save(fig,'figure_02_runtime_speedup')
    # Figure 3: scaling, sampled measured profiles, 5 repeated timings per profile/size.
    scale=[];fig,ax=plt.subplots(1,3,figsize=(13,4))
    for pi,p in enumerate(PHASES):
        rr=[r for r in assignments if r['phase']==p and int(r['sorted_frame'])>=W]; frames=np.unique(np.linspace(int(rr[0]['sorted_frame']),int(rr[-1]['sorted_frame']),min(6,len(rr))).astype(int))
        per={64:{'scan':[],'heap':[]},256:{'scan':[],'heap':[]},512:{'scan':[],'heap':[]},1024:{'scan':[],'heap':[]}}
        for t in frames:
            nv=float(assignments[t]['noise_proxy']); hwin=H[max(0,t-W):t]; gh=np.maximum(np.abs(hwin.mean(0))**2-nv/max(len(hwin),1),1e-12)/max(nv,1e-12)
            for n in per:
                g=gh[:n];budget=float(config['energy_budget_proxy'])*n/N
                for method,fn in [('scan',__import__('src.baseline',fromlist=['allocate_scan']).allocate_scan),('heap',__import__('src.modified',fromlist=['allocate_heap']).allocate_heap)]:
                    times=[]
                    for _ in range(5):
                        import time;st=time.perf_counter();res=fn(g,budget,GAP,BMAX);times.append(time.perf_counter()-st)
                    ms=statistics.median(times)*1000;per[n][method].append(ms)
                    scale.append({'phase':p,'frame':int(t),'tones':n,'method':method,'median_ms':ms,'bits':int(res.bits.sum()),'cost_per_increment_us':ms*1000/max(1,res.increments)})
        for method,color in [('scan',BLUE),('heap',ORANGE)]:
            means=[statistics.median(per[n][method]) for n in per];ax[pi].plot(list(per),means,marker='o',color=color,label=method)
        ax[pi].set_xscale('log',base=2);ax[pi].set_yscale('log');ax[pi].set_xticks([64,256,512,1024],['64','256','512','1,024']);ax[pi].set_title(p);ax[pi].set_xlabel('Tones');
    ax[0].set_ylabel('Median runtime (ms)');ax[0].legend();write('scaling_benchmarks.csv',scale);save(fig,'figure_03_scaling')
    # Figure 4: actual measured-profile budget sweep summary.
    fig,ax=plt.subplots(1,3,figsize=(13,4))
    for p in PHASES:
        dat=[r for r in sweep if r['phase']==p];groups=sorted(set(float(r['rho_scale']) for r in dat));
        def med(field,g):return statistics.median(float(r[field]) for r in dat if float(r['rho_scale'])==g)
        ax[0].plot(groups,[med('speedup',g) for g in groups],marker='o',label=p)
        ax[1].plot(groups,[med('bits',g) for g in groups],marker='o',label=p)
        ax[2].plot(groups,[med('utilization_pct',g) for g in groups],marker='o',label=p)
    for a in ax:a.set_xscale('log');a.set_xlabel('Relative budget scale');a.legend(fontsize=7)
    ax[0].set_ylabel('Scan / heap speed-up');ax[1].set_ylabel('Allocated bits');ax[2].set_ylabel('Measured energy proxy / budget (%)');save(fig,'figure_04_budget_sweep')
    # Figure 5: prediction error distributions, not pilot-count curves.
    fig,ax=plt.subplots(1,2,figsize=(10,4.5));
    ax[0].boxplot([[float(r['median_abs_log_gain_error']) for r in errors if r['phase']==p] for p in PHASES],tick_labels=PHASES,showfliers=False);ax[0].set_ylabel('Median absolute log-gain error');ax[0].tick_params(axis='x',rotation=15)
    ax[1].boxplot([[float(r['p90_abs_log_gain_error']) for r in errors if r['phase']==p] for p in PHASES],tick_labels=PHASES,showfliers=False);ax[1].set_ylabel('90th percentile absolute log-gain error');ax[1].tick_params(axis='x',rotation=15);save(fig,'figure_05_prediction_error')
    # Figure 6: phase risk-yield points for every policy.
    fig,ax=plt.subplots(figsize=(8,5))
    for p in PHASES:
        for m,c in zip(METHODS,COLORS):
            r=next(x for x in summaries if x['phase']==p and x['method']==m)
            ax.scatter(float(r['mean_bits']),100*float(r['violation_rate']),color=c,marker={'static_B':'o','moving_B_to_C':'s','static_C':'^'}[p],label=f'{p} · {m}')
    ax.set_xlabel('Mean bits per frame');ax.set_ylabel('Budget violations (%)');ax.legend(fontsize=7,ncol=2);save(fig,'figure_06_risk_yield')
    # Figure 7: phase generalisation summary for violation rates and bits.
    fig,ax=plt.subplots(1,2,figsize=(11,4.5))
    for m,c in zip(METHODS,COLORS):
        rr=[next(x for x in summaries if x['phase']==p and x['method']==m) for p in PHASES]
        ax[0].plot(PHASES,[100*float(x['violation_rate']) for x in rr],marker='o',color=c,label=m)
        ax[1].plot(PHASES,[float(x['mean_bits']) for x in rr],marker='o',color=c,label=m)
    ax[0].set_ylabel('Violations (%)');ax[1].set_ylabel('Mean bits per frame');ax[1].legend(fontsize=7)
    for a in ax:a.tick_params(axis='x',rotation=15)
    save(fig,'figure_07_phase_generalisation')
    # Dashboard source data comes from result CSVs, not hand-entered experiment values.
    payload={'policy_comparison':summaries,'runtime':timing,'budget_sweep':sweep,'calibration':read('calibration_results.csv'),'phase_segmentation':segmentation_rows(assignments),'dataset':json.loads((ROOT/'dataset_validation.json').read_text())}
    page='''<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>0c5b Measured CSI Study</title><style>body{font:16px/1.5 system-ui;background:#f4f7fb;color:#17243a;max-width:1100px;margin:auto;padding:24px}section{background:white;padding:18px;margin:14px 0;border-radius:12px}table{border-collapse:collapse;width:100%}td,th{border-bottom:1px solid #ddd;padding:8px;text-align:left}img{max-width:100%}.warn{background:#fff1d6;padding:14px;border-left:4px solid #d99000}</style><h1>DICHASUS 0c5b measured-CSI study</h1><p class="warn">One continuous recording, not independent sessions. CSI snapshots are not transmitted pilots/noise-only measurements. Energy is a measured-CSI proxy, not RF transmit energy. Reported SNR is not independent noise truth.</p><label>Phase <select id="phase"><option>static_B</option><option>moving_B_to_C</option><option>static_C</option></select></label><div id="table"></div><h2>Figures</h2><div id="figs"></div><script>const D=__DATA__;function render(){let p=document.querySelector('#phase').value;let r=D.policy_comparison.filter(x=>x.phase===p);document.querySelector('#table').innerHTML='<table><tr><th>Policy</th><th>Frames</th><th>Violations</th><th>Mean bits</th><th>Mean excess %</th><th>Utilization %</th></tr>'+r.map(x=>`<tr><td>${x.method}</td><td>${x.frames}</td><td>${x.violations}</td><td>${(+x.mean_bits).toFixed(1)}</td><td>${(+x.mean_excess_pct).toFixed(2)}</td><td>${(+x.mean_utilization_pct).toFixed(2)}</td></tr>`).join('')+'</table>'}document.querySelector('#phase').onchange=render;render();document.querySelector('#figs').innerHTML=[1,2,3,4,5,6,7].map(i=>`<section><img src="figures/figure_0${i}_${['channel_allocation','runtime_speedup','scaling','budget_sweep','prediction_error','risk_yield','phase_generalisation'][i-1]}.png"></section>`).join('');</script>'''.replace('__DATA__',json.dumps(payload,separators=(',',':')))
    (ROOT/'results_dashboard.html').write_text(page,encoding='utf-8')

def write(name,rows):
    with (ROOT/name).open('w',newline='',encoding='utf-8') as f:w=csv.DictWriter(f,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)
def segmentation_rows(assignments):return [{'phase':p,'start_frame':min(int(x['sorted_frame']) for x in assignments if x['phase']==p),'end_frame':max(int(x['sorted_frame']) for x in assignments if x['phase']==p)} for p in PHASES]
if __name__=='__main__':main()
