# SealedLab

**Can your experiment actually fail?** Test the scoring rule, commit predictions before revealing labels and keep a record of what the evidence supports.

[**0.2.0**](https://github.com/uosew/sealedlab/releases/tag/v0.2.0) · Python 3.10+ · MIT · Standard library core

## Try it in a minute

```sh
pip install sealedlab
```

[PyPI](https://pypi.org/project/sealedlab/) · [Migration guide](https://github.com/uosew/sealedlab/blob/v0.2.0/README.md#migration-from-010)

The built-in NumPy runtime probe requires `python -m pip install "sealedlab[guard]"`. The example works without NumPy.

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

The example keeps everything in one process to illustrate integrity checks. For actual blinding, run the evaluator under a separate identity or machine. Give the solver only the public manifest, review that manifest for leaked labels and collect predictions separately. Store the truth digest before prediction and the receipt digest before reveal in a trusted, independently retained record. Local hashes alone provide neither access control nor proof of chronology. The source scan is a heuristic.

## What changed in 0.2.0?

![Audit of 12 failure families. The legacy workflow caught 200 of 1200 invalid trials and the candidate caught all 1200.](https://raw.githubusercontent.com/uosew/sealedlab/v0.2.0/results/audit.png)

Both versions accepted all 1,200 paired clean controls. Each family uses 100 seeded fixture variations of one contract. These counts describe the selected cases, not independent evidence about the prevalence of failures. The old version lacked several checks. The new workflow also requires caller-supplied anchors. In the resealing test the legacy default trusts the local checksum. Passing its optional original truth hash already protected against that particular change.

[Evaluation plan](https://github.com/uosew/sealedlab/blob/v0.2.0/benchmarks/PLAN.md) · [Legacy results](https://github.com/uosew/sealedlab/blob/v0.2.0/results/audit-0.1.0.csv) · [Candidate results](https://github.com/uosew/sealedlab/blob/v0.2.0/results/audit-0.2.0.csv) · [Runner](https://github.com/uosew/sealedlab/blob/v0.2.0/benchmarks/audit.py)

## Case study · Would you promote this result?

We replayed the [published mlx-abstain comparison](https://github.com/uosew/mlx-abstain/blob/856c902cb639557be17d4c9c8fc17e26a2288f4d/results/interval_comparison.csv). The screening question was whether adaptive intervals reduced the mean interval score **on both datasets** relative to ordinary split conformal.

![Thermal improvement of 7.31 percent and simulation regression of 0.40 percent](https://raw.githubusercontent.com/uosew/sealedlab/v0.2.0/results/mlx_case.png)

The six thermal comparisons improved. Five of six simulation comparisons got worse. The gate returns **NOT_PROMISING** for the two-dataset claim. Neither screening outcome authorizes deployment. These are previously seen results, including overlapping thermal windows. This replay checks the analysis of a public table and makes no claim of prospective validation.

[Claim card](https://github.com/uosew/sealedlab/blob/v0.2.0/results/mlx_case.md) · [48 input rows](https://github.com/uosew/sealedlab/blob/v0.2.0/examples/data/interval_comparison.csv) · [Source attribution](https://github.com/uosew/sealedlab/blob/v0.2.0/examples/data/LICENSE) · [Code](https://github.com/uosew/sealedlab/blob/v0.2.0/examples/mlx_case.py)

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

From the repository root, use a fresh Python environment. The audit runner overwrites its own versioned CSV only. The case study writes a dated card.

```sh
python -m pip install -e '.[dev,benchmark]'
python -m pytest -q
python examples/mlx_case.py
python benchmarks/audit.py
python benchmarks/plots.py
```

To repeat the legacy run, install `sealedlab==0.1.0` in a separate environment and run its Python on the same `benchmarks/audit.py` from the checkout root. Do not add the candidate to that environment's import path. The original source is [tagged v0.1.0](https://github.com/uosew/sealedlab/tree/v0.1.0). The [plan checksum](https://github.com/uosew/sealedlab/blob/v0.2.0/benchmarks/PLAN.sha256) identifies the local protocol. It is not a trusted timestamp.
