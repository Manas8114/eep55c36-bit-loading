# Remaining research limitations

- Only one DICHASUS measurement campaign is represented, despite ten recording files.
- Eight of the 18 specification-listed recordings were unavailable locally.
- No controlled transmitted-pilot observations or independent receiver noise-only measurements are available.
- Energy and noise quantities are derived from CSI/SNR and remain proxies; there is no physical transmit-power validation.
- Frames are temporally dependent, so frame counts do not supply independent-trial risk guarantees.
- Independent session/campaign generalization has not been tested; file-level separation is not a campaign holdout.
- Phase labels, especially mixed movement/static boundaries, are approximate.
- The allocator retains a binary64 stopping rule. Exact-rational checks found 23 one-bit oracle differences in 85 constructed boundary inputs and 24 tiny over-budget cases, max absolute about 4.6566e-11 around budget 838,835. These are numerical boundary findings, not meaningful physical RF-energy overruns.
- Calibration reports violation frequency and severity but the present selector does not directly optimize severity.
- Literature review is scoped rather than a systematic multi-database search; novelty is unproven.
- Final measured-workload CPU model, logical CPU count, timing warm-up details and complete OS build metadata were not recorded.
- MiKTeX failed before processing LaTeX due to denied Windows registry access; rendered-page inspection remains pending.
