# Dataset validation report: DICHASUS 0c5b

- Source: `C:\Users\msgok\OneDrive\Desktop\Project\research 09-11\eep55c36-bit-loading-main\data\dichasus\dichasus-0c5b.tfrecords` (318,046,141 bytes)
- SHA-256: `263d0a77696727c9ff973090d2c74e085dc34171876c1eeb05533eb5ebe3d082`
- Source specification SHA-256: `499a9468992a7ecd5712c7fa9c079e37297038f0c717db36275a10aa57a8cc52`
- Dataset: dichasus-0c5x, 1.272 GHz carrier, 50 MHz bandwidth.
- Records: 1,211; valid decoded: 1,211; malformed: 0; exact duplicate CSI arrays: 0.
- Every length and payload CRC32C verified. CSI shape: 32 x 1,024 x real/imag float32 per record. Per-record keys: CSI, SNR, CFO, GNSS position, GNSS standard deviation, timestamp.
- Timestamps in file order are not monotone; processing stable-sorts by timestamp before chronology-based segmentation. Timestamp span: 1616.184–1696.680 s.
- GNSS warning: coordinates may drift by several metres and are used only as approximate segmentation support, not precise position truth.

## Approximate phase segmentation

 - static_B: sorted frames 0–329 (330), time 1616.184–1635.864 s.
- moving_B_to_C: sorted frames 330–478 (149), time 1635.912–1645.224 s.
- static_C: sorted frames 479–1210 (732), time 1645.272–1696.680 s.


Method: 21-frame rolling median GNSS; approximate B/C endpoints from the first/last fifth; 0.25 m sustained displacement for 10 frames. This agrees with the record description (static, move, static) but remains approximate because GNSS is noisy. See `phase_assignments.csv` and Figure 1/7.
