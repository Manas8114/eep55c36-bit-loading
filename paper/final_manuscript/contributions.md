# Contribution assessment

## Central direction

Direction C is the most defensible: a recording-aware computational evaluation of a known greedy bit-loading method on measured CSI traces, with the energy estimand explicitly limited to a CSI/SNR-derived proxy. The heap comparison is a supporting engineering result. Calibration and CVaR are exploratory and should not be the central claims.

## What this paper contributes

1. A direct proof that cheapest-increment greedy loading maximizes bit count for the stated separable, discrete-convex energy model.
2. A transparent comparison of scan, heap and implementation alternatives on synthetic and measured-derived workloads, including exact-boundary caveats.
3. A CRC/hash-checked inventory and descriptive, file-preserving analysis of ten DICHASUS 0c5x recordings from one campaign.
4. A documented comparison of causal estimation and margin policies against a CSI/SNR-derived budget proxy, including calibration insufficiency and dependence limitations.

## Claims explicitly not made

- The heap data structure is not new.
- No new risk-control theorem or distribution-free calibration method is proposed.
- The study does not validate physical transmit energy, BER, or a radio link adaptation system.
- Ten recordings are not ten independent sessions/campaigns.
- The measured proxy results do not establish population or deployment risk.
