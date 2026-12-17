# A5 Romano-Wolf pilot note

**As-of:** 2026-06-15T06:44:34Z
**Status:** DRAFT, BULK-EXECUTOR / econometrics lane. Not canonical state. Records the Phase 1 pilot from `handoff/methods/romano_wolf_stepdown_spec_2026-06-15.md`. Reader: re-run `python3 romano_wolf.py` from `replication/` and re-read the current `PAPER.md` before acting; `rw_results.json` is the machine-readable output of record.

## What ran

`replication/romano_wolf.py` builds a reusable Romano-Wolf stepdown core plus Bonferroni and Holm, a Webb six-point wild-cluster bootstrap engine, and an exact token-permutation path, and applies them to A5. Output: `replication/rw_results.json`. Acceptance gate `ALL_PASS = True`.

## Findings

1. **Anchors reproduce exactly** (`anchor_check_passes = true`): baseline DiD beta -1.7, se 0.659, cluster-t p 0.0417, token randomization-inference p 0.429 with USDC ranked 3 of 7 in absolute effect. No correction was computed before the of-record statistics were reproduced.

2. **The reusable RW core is validated against both known limits**, so it is trustworthy to port to B2:
   - Independence limit: the adjusted p for the top hypothesis (0.096) matches the Sidak value within Monte Carlo error (absolute difference 0.003) and sits below the Bonferroni value (0.1035), as it must.
   - Full-dependence limit: with identical statistics across the family, the adjusted p equals the raw p exactly (0.0705).
   - Monotonicity in rank, m=1 degeneracy, and seed stability (max adjusted-p difference 0.0019 across seeds) all hold.

3. **Baseline DiD inference triangulation**: cluster-t 0.0417, token randomization inference 0.429, Webb wild-cluster bootstrap 0.362. The two routes that do not rely on the G-1 = 6 df asymptotic agree the cross-sectional DiD is not significant. With a single treated cluster even the wild bootstrap is fragile (MacKinnon and Webb), so the randomization inference is the route to trust.

4. **The event-study-horizon family is ill-posed for A5 and was dropped (documented, not buried)**: with a single treated unit and token fixed effects, each per-horizon treated coefficient is exactly identified off essentially one cluster, the cluster-robust se collapses toward zero, and the studentized statistic diverges (observed |t| near 1e15). A5 makes a shape-and-timing argument via the placebo-permutation envelope, not a per-horizon FWER family.

## Verdict

A5 is single-treated-unit randomization-inference territory, not multiplicity-correction territory. The pilot vindicates the paper's existing reliance on randomization inference and Conley-Taber over cluster-robust inference, and it confirms the (c) target evaluation: the Romano-Wolf payoff is at B2 (52 cross-sectional units, a coherent single-null family). The validated RW core ports there unchanged.

## Implications to route

- **A5 revision framing (BULK-EXECUTOR manuscript lane):** lead the causal argument with the time-series FDIC structural break (chow p 0.00121, not subject to the cross-sectional floor), the synthetic-control magnitude (USDC post/pre ratio 168.7 vs max placebo 11.4), and the mechanism evidence; present the cross-sectional DiD with its randomization-inference p, not the cluster-t p, as the honest cross-sectional number. The wild-cluster-bootstrap p (0.362) is a new confirming data point for the inference-robustness paragraph.
- **B2 port (next cycle):** carry `rw_stepdown`, `bonferroni`, `holm`, and the Webb wild-cluster bootstrap into `B2_governance_concentration/exhibits/romano_wolf_stepdown.py`; resample at the protocol (N=52); studentize the sector-contrast Kruskal-Wallis and the Spearman correlations; report raw, Bonferroni, Holm, and RW side by side. Honor HALT-2 if the sector contrast flips.
