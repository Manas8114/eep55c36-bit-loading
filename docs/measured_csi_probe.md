# Measured-channel probe: DICHASUS 0c53

## Data and provenance

The probe uses the public `dichasus-0c53.tfrecords` record from the DICHASUS 0c5x outdoor campus CSI dataset. Dataset authors: Florian Euchner and Marc Gauger, 2021, DaRUS DOI [10.18419/DARUS-2186](https://doi.org/10.18419/DARUS-2186), CC BY 4.0. The file is 81,415,610 bytes and `spec.json` identifies the transmitter as static at position A. The recording contains 310 CSI snapshots over 26.4 seconds. The record's CSI tensor has shape 32 antennas x 1,024 subcarriers x (real, imaginary); reported SNR is per antenna.

## Probe protocol

- Use antenna index 0 and all 1,024 subcarriers.
- Estimate the complex channel from the first 20 measured CSI snapshots.
- Estimate a scalar noise-variance proxy as the median over those snapshots of mean antenna-0 CSI power divided by the per-antenna reported SNR in linear units. Apply a first-order subtraction `noise_variance / 20` to the channel-power numerator.
- Choose the energy budget from the calibration estimate to target five bits per tone under the existing gap model.
- Hold that estimate and budget fixed; evaluate snapshots 20 through 309 (290 frames) against each snapshot's measured channel. Compare plug-in, 5% fixed margin, and the 16% margin selected by the separate synthetic SNR-envelope study. For each policy, compare scan and heap timing and allocation agreement.

## Results

| Policy | Violations | Mean bits/frame | Median scan | Median heap | Median speed-up |
|---|---:|---:|---:|---:|---:|
| Plug-in | 0/290 | 5,120 | 15.90 ms | 1.20 ms | 13.15x |
| Fixed 5% | 0/290 | 5,050 | 15.76 ms | 1.20 ms | 13.05x |
| Synthetic-envelope 16% | 0/290 | 4,882 | 15.12 ms | 1.14 ms | 13.03x |

Scan/heap allocations agreed on every measured frame. All three policies had zero observed overspend in this recording. The 16% margin reduced the mean allocation by 238 bits/frame versus plug-in. Raw rows, summary, and full configuration are in `results/measured_csi_0c53/`.

## Interpretation limits

This is a **measured-channel proxy**, not a direct validation of the simulator's pilot/noise-only observation model. The first 20 CSI records are consecutive channel sounder snapshots, not transmitted pilot observations; per-antenna SNR is reduced to one scalar noise proxy. The held-out frames are from one short static-position recording and are temporally dependent. The noise variance and energy budget are model choices, and the 5% and 16% margins were not calibrated on this measured record. Therefore zero of 290 violations is a descriptive result only; no binomial confidence interval or general reliability claim is appropriate. The synthetic guarantee does not transfer to these measurements.

For stronger external validation, collect or obtain measured channel data with known pilot observations, noise-only samples or a validated per-tone noise estimate, repeated independent sessions/positions, and a preregistered calibration/test split at the session level. Report scan/heap agreement and runtime alongside bit yield, violations, overspend distribution, and uncertainty intervals that respect session clustering.
