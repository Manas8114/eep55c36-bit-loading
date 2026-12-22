"""Validate/decode DICHASUS 0c5b; writes only into this experiment directory."""
import csv, hashlib, json, math, sys
from collections import Counter
from pathlib import Path
import numpy as np
from tfrecord_reader import iter_records, parse_tensor

ROOT=Path(__file__).resolve().parent
DATA=ROOT.parents[1]/'data'/'dichasus'/'dichasus-0c5b.tfrecords'
SPEC=ROOT/'spec.json'
OUT=ROOT/'processed'; OUT.mkdir(exist_ok=True)

def sha256(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(4*1024*1024),b''): h.update(block)
    return h.hexdigest()

def main():
    spec=json.loads(SPEC.read_text(encoding='utf-8'))
    counts=Counter(); errors=[]; rows=[]; h0=[]; hashes=[]; csi_shape=None
    for index,record in enumerate(iter_records(DATA)):
        counts['records']+=1; counts.update({f'feature:{k}':1 for k in record})
        required=('csi','snr','cfo','pos-gnss','stddev-gnss','time')
        missing=[key for key in required if key not in record or record[key] is None]
        if missing: errors.append({'index':index,'missing':missing}); continue
        csi=parse_tensor(record['csi']); snr=parse_tensor(record['snr']); cfo=parse_tensor(record['cfo'])
        pos=parse_tensor(record['pos-gnss']); std=parse_tensor(record['stddev-gnss'])
        t=float(record['time'][0])
        csi_shape=list(csi.shape); counts['csi_shape:'+str(csi.shape)]+=1
        finite=bool(np.isfinite(csi).all() and np.isfinite(snr).all() and np.isfinite(cfo).all() and np.isfinite(pos).all() and np.isfinite(std).all() and math.isfinite(t))
        if not finite: errors.append({'index':index,'error':'nonfinite feature'})
        if csi.shape != (32,1024,2) or snr.shape != (32,) or pos.shape != (3,):
            errors.append({'index':index,'error':'unexpected shape','csi':list(csi.shape),'snr':list(snr.shape),'pos':list(pos.shape)})
            continue
        ch=csi[...,0].astype(np.float32)+1j*csi[...,1].astype(np.float32)
        digest=hashlib.sha256(csi.tobytes()).hexdigest(); hashes.append(digest)
        h0.append(ch[0].astype(np.complex64))
        pwr=np.mean(np.abs(ch)**2,axis=1)
        rows.append({'frame':index,'time_s':t,'lat':float(pos[0]),'lon':float(pos[1]),'height_m':float(pos[2]),
                     'gnss_std_mean_m':float(np.mean(std)),'snr_median_db':float(np.median(snr)),
                     'snr_min_db':float(np.min(snr)),'snr_max_db':float(np.max(snr)),
                     'csi_power_median':float(np.median(pwr)),'csi_power_ant0':float(np.mean(np.abs(ch[0])**2)),
                     'cfo_median_hz':float(np.median(cfo)),'csi_sha256':digest})
    if not rows: raise RuntimeError('No valid CSI records decoded')
    with (OUT/'decoded_channel_ant0.npz').open('wb') as f:
        np.savez_compressed(f, channel=np.stack(h0), timestamps=np.array([r['time_s'] for r in rows]),
                            snr_db=np.array([r['snr_median_db'] for r in rows]),
                            gnss=np.array([[r['lat'],r['lon'],r['height_m']] for r in rows]))
    with (OUT/'record_features.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)
    dup=len(hashes)-len(set(hashes)); times=np.array([r['time_s'] for r in rows]);
    report={'source_file':str(DATA),'source_bytes':DATA.stat().st_size,'source_sha256':sha256(DATA),
            'spec_sha256':sha256(SPEC),'dataset_id':spec.get('identifier'),'carrier_hz':spec.get('frequency'),
            'bandwidth_hz':spec.get('bandwidth'),'record_count':counts['records'],'valid_records':len(rows),
            'exact_duplicate_csi_records':dup,'missing_or_malformed_records':errors,
            'features_per_record':{k:v for k,v in counts.items() if k.startswith('feature:')},
            'csi_shapes':dict((str(k).removeprefix('csi_shape:'),v) for k,v in counts.items() if k.startswith('csi_shape:')),
            'timestamp_min_s':float(times.min()),'timestamp_max_s':float(times.max()),
            'timestamp_strictly_increasing':bool(np.all(np.diff(times)>0)),
            'metadata_warnings':spec.get('warnings',[]),
            'checksum_validation':'all TFRecord length and payload CRC32C checks passed'}
    (ROOT/'dataset_validation.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2))
    print('feature summary',rows[0])

if __name__=='__main__': main()
