# Final DICHASUS recording-aware study

This study is separate from results/final, results/measured_csi_0c53 and experiments/real_calibration_0c5b. It reads local DICHASUS source files without editing them. All 18 recordings described by the copied dataset spec are inventoried; this environment contains 0c53–0c5c only. The official record is CC BY 4.0, DOI 10.18419/DARUS-2186. Network access to the official host was unavailable during execution, so missing files were not downloaded or substituted.

The reusable dataset_loader yields full 32x1024 complex CSI and metadata per frame, validates features and preserves recording/frame identity. The experiment selects antenna 0 for comparison to the original single-vector allocator. It sorts time only within each file and never concatenates channel history across recording boundaries. All local files belong to one campaign. GNSS warnings and approximate phase annotation are recorded.

Energy risk is always a CSI/SNR-derived model proxy. The data lack controlled pilot samples and independent noise-only measurements. No result here is physical RF energy compliance or independent-campaign generalization. The calibration module reports insufficient independent recording evidence and uses 16% only as a transparent fallback/comparator.

Run from repository root:

    python experiments/final_research_study/run_all.py
    python -m pytest experiments/final_research_study/tests -q

The full run writes the requested CSV/JSON artifacts, publication figures, dashboard and final report here. Large full-array copies are not created; raw data is decoded lazily and preserved. Available stages are all, validate, analyze, figures, report and verify; validate rebuilds inventory and checks records, while the other stages currently execute the full analysis workflow from source files.
