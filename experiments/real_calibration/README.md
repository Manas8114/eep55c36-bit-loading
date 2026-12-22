# Real-calibration study: current evidence and execution boundary

This directory is a separate experimental version. It does not overwrite the original synthetic study or the first 0c53 proxy study.

## Inventory and current conclusion

The only available measurement is DICHASUS `dichasus-0c53.tfrecords`, one static-position channel-sounder recording with 310 snapshots over 26.4 seconds. Its genuine CSI and per-antenna SNR are available, but it does not contain transmitted pilot waveforms/observations or noise-only captures. It is one recording session at one position. Therefore it cannot support the requested independent-session train/validation/test evaluation, direct pilot/noise uncertainty calibration, antenna/position generalisation, or a valid population confidence interval.

The existing probe in `run_measured_csi_probe.py` is retained as a **measured-channel proxy**. It uses 20 adjacent CSI records to form one fixed gain estimate, derives a scalar noise proxy from the SNR field, and reuses that estimate for 290 subsequent frames. It is not upgraded or relabeled as the requested genuine pilot/noise experiment.

The independently audited proxy result is 0/290 observed violations for plug-in, fixed 5%, and imported synthetic 16% margins, with 5,120 / 5,050 / 4,882 mean bits per frame. Thus this data do not show risk calibration improving measured violations. A single time-correlated static trace cannot establish broader reliability.

## Why the main study cannot be completed from this record

| Requirement | Available? | Evidence / consequence |
|---|---|---|
| Measured channel coefficients | Yes | 32 x 1,024 complex CSI per record |
| Per-antenna reported SNR | Yes | Not a per-tone noise-only observation |
| Actual pilot samples/waveforms | No | Cannot reproduce the project's pilot likelihood |
| Noise-only samples | No | Cannot independently estimate per-tone noise variance |
| Independent reference channel estimate | No | CSI snapshots are the only channel observations |
| Multiple sessions | No | One 0c53 record |
| Multiple positions/environments | No | Static position A only |
| Session-level held-out test | No | No independent sessions to split |
| Equipment acquisition access | Not provided | No SDR/channel sounder availability or acquisition permission is documented |

No additional measurements, synthetic substitutes, or invented sessions are created here. The exact physical acquisition requirement is a channel sounder or SDR capture that stores synchronized pilot observations, noise-only observations, reference CSI, timestamps, antenna/subcarrier metadata, and repeat recordings at multiple positions and sessions.

## Preserved proxy artifacts

The source record, `spec.json`, and provenance note remain in `data/measured/dichasus-0c53/`. The prior proxy script, raw/summary CSVs, and figures remain untouched in their original paths. The original synthetic study and frozen snapshots also remain untouched.

When suitable measurements exist, implement the full calibration study in a new version under this directory: session-level split manifest; training-only uncertainty estimator; validation-only policy selection; locked test; block/session-aware uncertainty; scan/heap timings; raw per-frame and per-session outputs; figure data; and generated report/dashboard. Until then, risk calibration on measured data and channel generalisation are **not established**.
