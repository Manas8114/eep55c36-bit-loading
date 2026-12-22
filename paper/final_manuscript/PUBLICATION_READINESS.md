# Publication readiness gate

| Requirement | Status | Evidence | Remaining work |
|---|---|---|---|
| Mathematical correctness | SUPPORTED | Greedy prefix proof in `main.tex`; model matches `src/baseline.py` | Add conservative numerical-feasibility contract if strict budget safety is required |
| Algorithm correctness | PARTIALLY SUPPORTED | Scan/heap agreement on 50 saved profiles, 20 brute-force cases; 85 exact boundary stress cases | Broaden property tests; resolve tiny strict-feasibility boundary behavior |
| Experimental integrity | VERIFIED for saved run | Independent frontier recomputation matches `policy_frame_results.csv` and `risk_yield_frontier.csv`; source files preserved | Reproduce on a separately provisioned environment |
| Dataset provenance | VERIFIED for 10 local files | Hashes/counts/CRC/shape checks in inventory/provenance; official record DOI/license | Obtain/verify 8 unavailable files where network permits |
| Statistical validity | NOT ESTABLISHED for measured risk | Dependence documented; insufficient independent recordings returned; no physical risk claim | Independent campaigns; frozen selection/test split; dependence-valid intervals |
| Literature review | PARTIALLY SUPPORTED | Primary DOI/proceedings/publisher records cited; scoped comparison included | Systematic multi-database search, screening log, full-text review and advisor check |
| Research novelty | NOT ESTABLISHED | Heap is standard; no new theorem or risk-control method | Identify and validate a distinct contribution beyond evaluation |
| Reproducibility | PARTIALLY SUPPORTED | Runner, config, tests, checksums, CSVs, figure script and compile steps | Add environment/hardware capture, lockfile, Git commit, external data availability |
| Figure quality | SUPPORTED | Four regenerated publication PNG/PDF pairs, built from saved CSVs | Final venue template sizing and independent proofread |
| LaTeX PDF build | COMPILED AND INSPECTED | IEEEtran conference source, BibTeX complete, six rendered pages visually checked | Adapt to target venue and confirm its submission checklist |
| Runtime summary | CORRECTED | `runtime_benchmarks.csv`, manuscript consistency report and runtime erratum | Use 4.97x/6.62x/6.24x/7.79x paired-ratio medians; historical report values are stale |
| Academic writing | DRAFT COMPLETE | Full LaTeX manuscript and explicit scope | Advisor coauthor review, citation/claim line edit, venue formatting |
| Limitations | VERIFIED as disclosed | Single campaign, proxy, missing records, dependence, precision caveats in text | None for disclosure; additional evidence needed for stronger claims |
| Attribution/licensing | SUPPORTED | DICHASUS DOI and CC BY 4.0 noted | Confirm required attribution wording and author/AI declarations for chosen venue |

## Verdict

**NOT YET SUITABLE FOR RESEARCH PUBLICATION.** The draft is suitable as a master's dissertation chapter or an applied engineering evaluation after advisor review. Before a research-paper submission: conduct a comprehensive novelty review; acquire independent measured campaigns and physical pilot/noise references; pre-register the risk estimand and calibration objective; validate numerical feasibility boundaries; record a pinned software/hardware environment; and reproduce the primary figures/results from a fresh environment.
