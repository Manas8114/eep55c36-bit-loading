"""Run the supported 0c5b measured-CSI proxy study; writes only here."""
import csv, hashlib, json, statistics, sys, time
from pathlib import Path
import numpy as np
from scipy.stats import beta
from tfrecord_reader import iter_records, parse_tensor
ROOT=Path(__file__).resolve().parent
REPO=ROOT.parents[1]
DATA=REPO/'data'/'dichasus'/'dichasus-0c5b.tfrecords'
OUT=ROOT/'results'; OUT.mkdir(exist_ok=True)
GAP=10**(9.8/10); BMAX=15; N=1024; W=20
sys.path.insert(0,str(REPO))
from src.modified import allocate_heap
from src.baseline import allocate_scan
from src.metrics import allocation_energy

def write_csv(path, rows):
    with path.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def cp_upper(k,n,alpha):
    return 1.0 if k==n else (1-alpha**(1/n) if k==0 else float(beta.ppf(1-alpha,k+1,n-k)))

def load():
    rows=[]; channels=[]
    for rec_i,r in enumerate(iter_records(DATA)):
        c=parse_tensor(r['csi']); s=parse_tensor(r['snr']); p=parse_tensor(r['pos-gnss']); sd=parse_tensor(r['stddev-gnss']); t=float(r['time'][0]); cfo=parse_tensor(r['cfo'])
        h=(c[0,:,0]+1j*c[0,:,1]).astype(np.complex64)
        nv=float(np.mean(np.abs(h)**2)/(10**(float(s[0])/10)))
        rows.append({'source_record':rec_i,'time_s':t,'lat':float(p[0]),'lon':float(p[1]),'height_m':float(p[2]),'gnss_std_mean_m':float(np.mean(sd)),'snr_ant0_db':float(s[0]),'noise_proxy':nv,'channel_power':float(np.mean(np.abs(h)**2)),'cfo_ant0_hz':float(cfo[0])})
        channels.append(h)
    idx=np.argsort([r['time_s'] for r in rows],kind='stable')
    rows=[rows[i] for i in idx]; channels=np.stack([channels[i] for i in idx]); return rows,channels

def segment(rows):
    xy=np.array([[r['lat'],r['lon']] for r in rows]); n=len(rows)
    smooth=np.stack([np.median(xy[max(0,i-10):min(n,i+11)],axis=0) for i in range(n)])
    scale=np.array([111000.,73000.]); b=np.median(smooth[:n//5],axis=0); c=np.median(smooth[4*n//5:],axis=0)
    db=np.linalg.norm((smooth-b)*scale,axis=1); dc=np.linalg.norm((smooth-c)*scale,axis=1)
    def sustained(mask):
        for i in range(0,n-10):
            if mask[i:i+10].all(): return i
        return n
    move=sustained(db>.25); arrive=sustained(dc<.25)
    if not 0<move<arrive<n: raise RuntimeError(f"ambiguous phase boundaries move={move}, arrival={arrive}; inspect GNSS/channel plot")
    labels=np.array(['static_B']*n,dtype=object); labels[move:arrive]='moving_B_to_C';labels[arrive:]='static_C'
    for i,r in enumerate(rows): r.update(sorted_frame=i,phase=labels[i],distance_from_B_m=float(db[i]),distance_from_C_m=float(dc[i]))
    return labels,move,arrive

def gain_estimate(channels, rows, t):
    hist=channels[t-W:t]; h=hist.mean(axis=0)
    nv=float(np.median([rows[j]['noise_proxy'] for j in range(t-W,t)]))
    return np.maximum(np.abs(h)**2-nv/W,1e-12)/nv

def true_gain(ch, row): return np.maximum(np.abs(ch)**2/max(row['noise_proxy'],1e-12),1e-12)

def choose_budget(g):
    lo,hi=1e-8,float(np.max(1/g)*GAP*(2**BMAX)*N)
    for _ in range(60):
        m=(lo+hi)/2
        if allocate_heap(g,m,GAP,BMAX).bits.mean()<5: lo=m
        else: hi=m
    return hi

def allocate_metrics(g_hat,g_true,budget,margin):
    a=allocate_heap(g_hat,budget*(1-margin),GAP,BMAX); e=allocation_energy(a.bits,g_true,GAP)
    return {'margin':margin,'bits':int(a.bits.sum()),'energy_proxy':e,'budget':budget,'utilization_pct':100*e/budget,'violation':int(e>budget),'excess_pct':max(0.,100*(e/budget-1))}

def block_ci(values,block=25,reps=2000,seed=8055):
    x=np.asarray(values,dtype=float); chunks=[x[i:i+block] for i in range(0,len(x),block)]
    rng=np.random.default_rng(seed); means=[]
    for _ in range(reps):
        sample=[chunks[i] for i in rng.integers(0,len(chunks),len(chunks))]
        means.append(np.concatenate(sample).mean())
    return np.quantile(means,[.025,.975]).tolist(),len(chunks)

def main():
    rows,H=load(); labels,move,arrive=segment(rows); n=len(rows)
    seg=[]
    for name in ('static_B','moving_B_to_C','static_C'):
        ids=np.where(labels==name)[0]; seg.append({'phase':name,'start_sorted_index':int(ids[0]),'end_sorted_index_inclusive':int(ids[-1]),'frames':len(ids),'start_time_s':rows[ids[0]]['time_s'],'end_time_s':rows[ids[-1]]['time_s']})
    write_csv(ROOT/'phase_segmentation.csv',seg)
    # Data-derived budget from training-only early static-B prediction profiles.
    train=range(max(W,20),100); budgets=[]
    for t in train: budgets.append(choose_budget(gain_estimate(H,rows,t)))
    budget=float(np.median(budgets))
    cal=range(100,180); margins=np.round(np.arange(0,.5001,.02),2); candidates=[]
    cal_cache=[]
    for t in cal:
        gh=gain_estimate(H,rows,t); gt=true_gain(H[t],rows[t])
        for margin in margins:
            cal_cache.append((t,margin,allocate_metrics(gh,gt,budget,float(margin))))
    for margin in margins:
        rr=[x[2] for x in cal_cache if x[1]==margin]; k=sum(x['violation'] for x in rr)
        bound=cp_upper(k,len(rr),.05/len(margins))
        candidates.append({'margin':float(margin),'calibration_frames':len(rr),'violations':k,'bonferroni_cp_upper':bound,'mean_bits':statistics.mean(x['bits'] for x in rr),'meets_descriptive_target':int(bound<=.10)})
    feasible=[r for r in candidates if r['meets_descriptive_target']]
    calibrated=max(feasible,key=lambda r:(r['mean_bits'],-r['margin']))['margin'] if feasible else float(min(candidates,key=lambda r:(r['bonferroni_cp_upper'],-r['mean_bits']))['margin'])
    write_csv(ROOT/'calibration_results.csv',candidates)
    (ROOT/'experiment_config.json').write_text(json.dumps({'tones':N,'history_window':W,'energy_budget_proxy':budget,'risk_target_screen':.1,'selected_empirical_margin':calibrated,'phase_boundaries_sorted_index':{'movement_start':move,'static_C_start':arrive},'calibration_frames':'static B indices 100-179','validation_frames':'static B indices 180-249','heldout_B_frames':f'{250}-{move-1}','movement_frames':f'{move}-{arrive-1}','static_C_frames':f'{arrive}-{n-1}','caveat':'Reported SNR-derived scalar is only a noise proxy; CSI snapshots are not pilots/noise-only measurements; frames are dependent; Bonferroni bound is not valid under temporal dependence.'},indent=2),encoding='utf-8')
    policies={'plugin':0.,'fixed_5pct':.05,'fixed_16pct':.16,'empirical_calibrated':calibrated}
    eval_rows=[]
    for t in range(250,n):
        gh=gain_estimate(H,rows,t); gt=true_gain(H[t],rows[t])
        for name,margin in policies.items():
            z=allocate_metrics(gh,gt,budget,margin); z.update(frame=t,time_s=rows[t]['time_s'],phase=labels[t],method=name,source_record=rows[t]['source_record'],snr_db=rows[t]['snr_ant0_db']); eval_rows.append(z)
    write_csv(ROOT/'heldout_frame_results.csv',eval_rows)
    summary=[]
    for phase in ('static_B','moving_B_to_C','static_C'):
        for method in policies:
            rr=[r for r in eval_rows if r['phase']==phase and r['method']==method]
            ci,blocks=block_ci([r['violation'] for r in rr]) if rr else ([None,None],0)
            summary.append({'phase':phase,'method':method,'frames':len(rr),'blocks_25f':blocks,'violations':sum(r['violation'] for r in rr),'violation_rate':statistics.mean(r['violation'] for r in rr) if rr else None,'block_bootstrap_ci_low':ci[0],'block_bootstrap_ci_high':ci[1],'mean_bits':statistics.mean(r['bits'] for r in rr) if rr else None,'median_bits':statistics.median(r['bits'] for r in rr) if rr else None,'mean_excess_pct':statistics.mean(r['excess_pct'] for r in rr) if rr else None,'max_excess_pct':max((r['excess_pct'] for r in rr),default=None),'mean_utilization_pct':statistics.mean(r['utilization_pct'] for r in rr) if rr else None})
    write_csv(ROOT/'policy_comparison.csv',summary)
    # Scan/heap repeated timings on actual estimated CSI profiles, sampled evenly within each phase.
    timing=[]
    for phase in ('static_B','moving_B_to_C','static_C'):
        ids=np.where(labels==phase)[0]; ids=ids[(ids>=W)]
        if not len(ids): continue
        sample=np.unique(np.linspace(ids[0],ids[-1],min(12,len(ids))).astype(int))
        for t in sample:
            gh=gain_estimate(H,rows,int(t)); alloc=allocate_heap(gh,budget,GAP,BMAX); scan_t=[];heap_t=[]
            for rep in range(9):
                st=time.perf_counter();a=allocate_scan(gh,budget,GAP,BMAX);scan_t.append((time.perf_counter()-st)*1000)
                st=time.perf_counter();b=allocate_heap(gh,budget,GAP,BMAX);heap_t.append((time.perf_counter()-st)*1000)
            timing.append({'phase':phase,'frame':int(t),'tones':N,'bits':int(alloc.bits.sum()),'scan_heap_agree':int(np.array_equal(a.bits,b.bits)),'scan_median_ms':statistics.median(scan_t),'scan_mad_ms':statistics.median(abs(x-statistics.median(scan_t)) for x in scan_t),'heap_median_ms':statistics.median(heap_t),'heap_mad_ms':statistics.median(abs(x-statistics.median(heap_t)) for x in heap_t),'paired_speedup_median':statistics.median(np.array(scan_t)/np.array(heap_t))})
    write_csv(ROOT/'runtime_benchmarks.csv',timing)
    # budget sweep per phase on evenly sampled actual channel estimates
    sweeps=[]
    for phase in ('static_B','moving_B_to_C','static_C'):
        ids=np.where(labels==phase)[0]; ids=ids[(ids>=W)]
        sample=np.unique(np.linspace(ids[0],ids[-1],min(12,len(ids))).astype(int))
        for rho_scale in (.01,.03,.1,1,10,40):
            for t in sample:
                gh=gain_estimate(H,rows,int(t)); emax=budget*rho_scale/10
                st=time.perf_counter();a=allocate_scan(gh,emax,GAP,BMAX);ts=time.perf_counter()-st
                st=time.perf_counter();b=allocate_heap(gh,emax,GAP,BMAX);th=time.perf_counter()-st
                gt=true_gain(H[t],rows[t]); energy=allocation_energy(a.bits,gt,GAP)
                sweeps.append({'phase':phase,'frame':int(t),'rho_scale':rho_scale,'budget':emax,'bits':int(a.bits.sum()),'utilization_pct':100*energy/emax,'violation':int(energy>emax),'speedup':ts/th if th else None,'agreement':int(np.array_equal(a.bits,b.bits))})
    write_csv(ROOT/'budget_sweep.csv',sweeps)
    # Per-frame estimate/channel error and empirical prediction bound coverage (all future rows).
    errors=[]
    for t in range(W,n):
        gh=gain_estimate(H,rows,t); gt=true_gain(H[t],rows[t]); errors.append({'frame':t,'phase':labels[t],'time_s':rows[t]['time_s'],'median_abs_log_gain_error':float(np.median(np.abs(np.log(np.maximum(gh,1e-12))-np.log(gt)))),'p90_abs_log_gain_error':float(np.quantile(np.abs(np.log(np.maximum(gh,1e-12))-np.log(gt)),.9))})
    write_csv(ROOT/'channel_estimation_results.csv',errors)
    val=[x['p90_abs_log_gain_error'] for x in errors if x['phase']=='static_B' and 180<=x['frame']<250]
    bound=float(np.quantile(val,.9)) if val else None
    cover=[]
    for phase in ('static_B','moving_B_to_C','static_C'):
        es=[x for x in errors if x['phase']==phase]
        cov=np.mean([x['p90_abs_log_gain_error']<=bound for x in es]) if es and bound is not None else None
        cover.append({'phase':phase,'frames':len(es),'validation_derived_p90_error_bound':bound,'coverage':float(cov) if cov is not None else None})
    dependence={}
    powers=np.mean(np.abs(H)**2,axis=1)
    for phase in ('static_B','moving_B_to_C','static_C'):
        vals=powers[labels==phase]; ac=float(np.corrcoef(vals[:-1],vals[1:])[0,1]) if len(vals)>2 and np.std(vals)>0 else None
        neff=(len(vals)*(1-ac)/(1+ac)) if ac is not None and ac>-0.99 else None
        dependence[phase]={'frames':len(vals),'lag1_autocorrelation_mean_antenna0_power':ac,'rough_ar1_effective_n':max(1.,min(len(vals),neff)) if neff is not None else None}
    sens={}
    for phase in ('static_B','moving_B_to_C','static_C'):
        sens[phase]={}
        for method in policies:
            rr=[r for r in eval_rows if r['phase']==phase and r['method']==method]
            sens[phase][method]={}
            for block in (10,25,50):
                ci,blocks=block_ci([r['violation'] for r in rr],block=block)
                sens[phase][method][str(block)]={'blocks':blocks,'rate_ci':ci}
    (ROOT/'statistical_analysis.json').write_text(json.dumps({'autocorrelation_note':'frames are time-ordered and dependent; AR(1) effective sample sizes are rough diagnostics only; moving-block bootstrap intervals are descriptive within this single recording, not independent-session uncertainty','block_length_sensitivity':sens,'dependence_by_phase':dependence,'bootstrap_replicates':2000,'empirical_error_bound_from_validation':bound,'prediction_bound_coverage_by_phase':cover,'independent_sessions':1,'generalisation_to_independent_sessions':'not established','empirical_margin':calibrated,'calibration_confidence_bounds':'reported for reference only; binomial independence assumption is violated by temporal dependence'},indent=2),encoding='utf-8')
    # save phase labels alongside indexed record features
    write_csv(ROOT/'phase_assignments.csv',rows)
    print(json.dumps({'frames':n,'movement_start':move,'static_C_start':arrive,'selected_empirical_margin':calibrated,'summary':summary,'timing_records':len(timing),'budget_sweep_records':len(sweeps)},indent=2))

if __name__=='__main__': main()
