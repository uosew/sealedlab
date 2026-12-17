# SealedLab 0.2.0 local evaluation plan

Compare the unmodified v0.1.0 source and the candidate in separate Python processes.
Seed 4217. Use 100 distinct fixtures per family with a clean paired control.
Count a rejection only for a documented exception, negative check or invalid status.
Unexpected exceptions abort the run. Require 100% detection and zero clean rejections.

1. Constant scorer despite a declared expected outcome
2. Duplicate mutation name masking a failed test
3. Malformed digest in a confirmed card
4. Changed preregistration before promotion
5. Changed artifact before promotion
6. Unavailable mandatory canary
7. Modified last ledger row
8. Removed ledger suffix
9. Predictions changed after commitment
10. Truth and local checksum replaced after commitment
11. Screening presented as confirmation
12. Activation with incomplete evidence

Use externally retained reference digests where supported. Legacy APIs use their native
checks. Report unsupported protections explicitly. These deterministic fixtures exercise
contracts, not independent samples or an estimate of real-world incident rates.

## Retrospective consistency check

Use uosew/mlx-abstain commit 856c902cb639557be17d4c9c8fc17e26a2288f4d,
results/interval_comparison.csv, SHA-256
afd7888b674b7f0f0fa7c96d7dd8203949ea5d44be4c2e8b367a14a3bf86e362.
This outcome was known before this plan. No prospective validation is implied.
Compare mlx-abstain to Split within each of 2 datasets × 2 models × 3 horizons.
For each dataset average 100 × (1 − score_mlx / score_split) with equal weights.
Screen for a positive mean in BOTH datasets. Missing, duplicate or invalid cells
invalidate the analysis. Otherwise report PROMISING or NOT_PROMISING. No activation.
