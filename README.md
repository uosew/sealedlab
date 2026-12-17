# SealedLab

[![PyPI version](https://img.shields.io/pypi/v/sealedlab.svg?color=00796b)](https://pypi.org/project/sealedlab/) [![Tests on main](https://github.com/uosew/sealedlab/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/uosew/sealedlab/actions/workflows/tests.yml) [![Python versions tested](https://img.shields.io/badge/python-3.10%20%E2%80%93%203.14-3866a3)](.github/workflows/tests.yml) [![MIT license](https://img.shields.io/badge/license-MIT-52677d)](LICENSE)

**Would your experiment still pass if the predictions changed after you saw the answers?**

SealedLab helps you catch that change. Record the evaluation plan, commit predictions before revealing labels, and test whether your scoring rule can reject a bad result. The Python core has no runtime dependencies.

```sh
pip install sealedlab
```

[Quickstart](#try-it-in-a-minute) · [Benchmark](#what-the-audit-measures) · [Real case study](#a-claim-that-failed-screening) · [Migration guide](#migration-from-010) · [Release notes](https://github.com/uosew/sealedlab/releases/tag/v0.2.0)

![On 12 constructed failure scenarios, v0.2.0 blocked 1,200 of 1,200 invalid runs and v0.1.0 blocked 200. Neither rejected a paired clean control.](results/audit_overview.png)

## Try it in a minute

Run this in an empty directory. First the evaluator verifies the prediction. Then the example edits that prediction and tries to reuse the original receipt.

```python
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import sealedlab as lab

with TemporaryDirectory() as work:
    panel = Path(work)
    truth_hash = lab.seal_truth(panel, {"A": 1}, {"A": {"input": 42}})
    predictions = panel / "predictions.json"
    predictions.write_text(json.dumps({"A": 1}))
    receipt = lab.commit_predictions(panel, predictions, truth_hash)
    truth, pred, audit = lab.open_truth(panel, predictions, truth_hash,
                                        receipt_sha256=receipt)
    print("Match", pred == truth, "Receipt verified", audit["seal_intact"])
    predictions.write_text(json.dumps({"A": 0}))
    try:
        lab.open_truth(panel, predictions, truth_hash, receipt_sha256=receipt)
    except lab.SealViolation as error:
        print("Blocked", error)
```

Expected output

```text
Match True Receipt verified True
Blocked predictions changed
```

The receipt binds the predictions, labels and public manifest to the same evaluation. The second call fails because the prediction file no longer matches that receipt.

> **For blind evaluation**, keep the private labels on a separate machine or under a separate identity. Give the solver only the reviewed public manifest. Have an independent reviewer retain the truth digest before prediction and the receipt digest before reveal. The single-process example demonstrates change detection. Hashes alone cannot hide labels or prove when a file existed.

## Which checks do you need?

| What could go wrong? | What to use | What you can inspect |
|---|---|---|
| A threshold changes after a run | [Preregistration and ledger](sealedlab/prereg.py) | File digest and externally saved checkpoint |
| Someone edits a prediction after reveal | [Sealed panel](sealedlab/sealed_panel.py) | Receipt and verified file hashes |
| A scoring rule always says yes | [Mutation suite](sealedlab/mutation.py) | Whether each registered change alters the verdict |
| A promising lead becomes a confirmed result | [Claim card](sealedlab/claim_card.py) | Stage, evidence, limitations and verdict |
| A policy goes live with incomplete evidence | [Registry](sealedlab/registry.py) | Claim, evidence, implementation and policy status |
| A required runtime check cannot run | [Runtime guard](sealedlab/runtime_guard.py) | `PASS`, `FAIL` or `UNAVAILABLE` |

For the built-in NumPy check, install `pip install "sealedlab[guard]"` and run `sealedlab canary`. The command exits with a nonzero status if the check fails or is unavailable.

## What the audit measures

We paired each invalid run with a clean control. The [evaluation plan](benchmarks/PLAN.md) defines 12 scenarios with 100 seeded input variations each. Two examples show why the checks matter.

- **A constant judge.** A mutation can produce the expected rejection even if the judge always rejects. SealedLab also checks that the verdict changed from the baseline.
- **A truncated log.** Removing the last line can leave a valid chain. Comparing its new head with an independently saved checkpoint exposes the missing entry.

| Outcome | v0.1.0 defaults | v0.2.0 with required digests |
|---|---:|---:|
| Invalid runs blocked | 200 / 1,200 | **1,200 / 1,200** |
| Invalid runs missed | 1,000 | **0** |
| Clean runs rejected | 0 / 1,200 | **0 / 1,200** |

These are repeated checks of specific failure modes. They do not estimate how often SealedLab will catch failures in other research projects. The comparison includes changes in procedure. For example, v0.1.0 could already detect replaced labels and a rewritten local checksum if the caller supplied the optional original truth digest.

<details>
<summary>See all 12 failure scenarios</summary>

![The two versions both blocked false confirmations and activation with incomplete evidence. The new workflow also blocked all ten other constructed failure types.](results/audit.png)

</details>

[Audit code](benchmarks/audit.py) · [v0.1.0 CSV](results/audit-0.1.0.csv) · [v0.2.0 CSV](results/audit-0.2.0.csv) · [Reproduce the results](#reproduce-locally)

## A claim that failed screening

Does [mlx-abstain](https://github.com/uosew/mlx-abstain) improve prediction intervals on **both** thermal data and nonlinear simulations? We replayed [48 published rows](examples/data/interval_comparison.csv) against a simple rule. Each dataset must show a positive mean reduction in interval score relative to split conformal. The score penalizes wide intervals and missed targets.

![Mean interval score fell by 7.31% on thermal data but rose by 0.40% in simulations. All six thermal comparisons and one of six simulations improved.](results/mlx_breakdown.png)

**Verdict · `NOT_PROMISING`** for the two-dataset claim. A pooled average would have hidden the regression in the simulations. The [claim card](results/mlx_case.md) preserves both results and explains the limits of this retrospective analysis. The outcomes were already public, and the thermal windows overlap.

[Replay code](examples/mlx_case.py) · [JSON evidence](results/mlx_case.json) · [Original table](https://github.com/uosew/mlx-abstain/blob/856c902cb639557be17d4c9c8fc17e26a2288f4d/results/interval_comparison.csv) · [Data license](examples/data/LICENSE)

## Migration from 0.1.0

| Component | Required practice |
|---|---|
| Preregistration | Save the SHA-256 of your plan before execution. Call `verify_file(path, digest)` before scoring. |
| Ledger | Single writer. Keep `head = ledger.checkpoint()` externally after every append. Pass it to `verify_chain(head)` and the next `append(..., expected_head=head)`. A stale checkpoint cannot protect later unrecorded entries. |
| Blind panel | Use a fresh directory, matching case IDs and a separate prediction file. Pin both digests as shown above. A changed file invalidates the receipt. |
| Mutation suite | Give each mutation a unique name. Use a deterministic judge and a copyable synthetic baseline. Every registered mutation must change the baseline verdict and meet its expectation. Coverage of the rules is the author's responsibility. |
| Claim cards | Supply a real plan, nonempty evidence, explicit limitations, artifact paths and a matching `artifact_hashes` mapping. Use paths relative to the working directory. Recheck files at promotion and export. A confirmed card also requires a passing `runtime_guard` report from `enforce()`. |
| Registry | A policy requires VALIDATED, COMPLETE and READY. These are operator assertions. Link a card with `claim_card` and `claim_sha256` for additional verification at activation, save and reload. Records with neither field retain the original status-only behavior. |
| Runtime | Run `sealedlab canary` or `enforce()` at entry. FAIL and UNAVAILABLE block strict execution. An unavailable NumPy probe requires installing the guard extra. Custom probes explicitly return a boolean `fired` or `mutation` result. |

Retain plans, artifact hashes and runtime reports with an independent reviewer. A party able to rewrite all files and all trusted references can manufacture a new history. No automatic external storage, signing service or encryption is included.

## Reproduce locally

From the current checkout, run these commands in a fresh virtual environment. The audit regenerates the installed version's CSV. The replay writes a dated claim card. The plotting commands redraw the figures from those files.

```sh
python -m pip install -e '.[dev,benchmark]'
python -m pytest -q
python benchmarks/audit.py
python examples/mlx_case.py
python benchmarks/plots.py
python -m benchmarks.overview
```

To repeat the legacy run, install `sealedlab==0.1.0` in a separate environment. Use that environment's Python to run `benchmarks/audit.py` from the checkout root with no local source override. The [v0.1.0 source](https://github.com/uosew/sealedlab/tree/v0.1.0) and [plan checksum](benchmarks/PLAN.sha256) are available for comparison.

## Contribute a failure case

[Open an issue](https://github.com/uosew/sealedlab/issues/new) with a minimal synthetic example, the verdict you expected and the verdict you observed. Include the SealedLab and Python versions. Keep private datasets and unrevealed labels out of the report.
