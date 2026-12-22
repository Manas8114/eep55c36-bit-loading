# Limitations

1. **One campaign.** Ten recordings are related segments/conditions from a single DICHASUS campaign, not ten independent sessions or campaigns.
2. **Missing source recordings.** The copied specification names 18 files, but 0c5d–0c64 are unavailable locally. Network/DNS restrictions prevented verified acquisition.
3. **No reference noise/pilots.** The recordings do not provide the controlled pilot and independent noise-only observations used in the synthetic estimator. Reported SNR does not replace those measurements.
4. **Proxy estimand.** Measured results compare a CSI/SNR-derived gain and energy proxy. They do not measure transmitter RF energy, joules, BER, or outage.
5. **Temporal dependence.** Adjacent frames are correlated. Frame counts and block-bootstrap summaries cannot be read as independent-trial risk intervals.
6. **Phase uncertainty.** GNSS drift is several metres. Mixed-recording phases use source descriptions and cautious trajectory rules; boundaries are approximate.
7. **Numerics.** Scan and heap agree in tested cases, but both can differ by one bit from an exact-rational boundary oracle. A separate exact binary64-input audit found tiny (~5.6e-17 relative maximum) over-budget cases. Strict numerical feasibility needs conservative rounding.
8. **Timing.** Final measured-derived timing uses three repeats, and the final-run artifact does not capture CPU model/OS build. Timings are machine-specific; exact timing reproduction is unavailable.
9. **Novelty.** Heap use is standard, and robust/adaptive methods have substantial prior art. This scoped literature review is not sufficient to establish journal-level novelty.
10. **Calibration.** Margin selection is still max-bit under a nominal violation-frequency screen. Severity is reported but not directly optimized, and one calibration recording cannot support a dependence-valid guarantee.
