"""Run once per installed version, from the checkout root."""

import csv
import json
import random
import tempfile
from pathlib import Path

import sealedlab as sl

SCENARIOS = (
    "constant",
    "duplicate",
    "digest",
    "prereg",
    "artifact",
    "unavailable",
    "tail",
    "truncate",
    "predictions",
    "reseal",
    "screening",
    "activation",
)
LEGACY = sl.__version__ == "0.1.0"


def check(kind, d, n, bad):
    if kind in ("constant", "duplicate"):

        def judge(x):
            if bad and kind == "constant":
                return "REJECTED"
            return "CONFIRMED" if x >= n else "REJECTED"

        suite = sl.MutationSuite(judge, n)
        if kind == "duplicate":
            suite.add("first", lambda x: x if bad else x - 1, expect="REJECTED")
        suite.add(
            "first" if bad and kind == "duplicate" else "drop",
            lambda x: x - 2,
            expect="REJECTED",
        )
        suite.verdict(n)
        return True
    if kind == "unavailable":
        result = {"available": False} if bad else {"available": True, "fired": False}
        return (
            sl.environment_report({"probe" + str(n): lambda: result})["status"]
            == "PASS"
        )
    if kind in ("tail", "truncate"):
        p = d / "ledger"
        log = sl.Ledger(p)
        log.append("start", "plan", trial=n)
        log.append("end", "complete", trial=n)
        head = None if LEGACY else log.checkpoint()
        if bad:
            lines = p.read_bytes().splitlines(keepends=True)
            p.write_bytes(
                lines[0]
                if kind == "truncate"
                else lines[0] + lines[1].replace(b"complete", b"changed")
            )
        return log.verify_chain() if LEGACY else log.verify_chain(head)
    if kind in ("predictions", "reseal"):
        sha = sl.seal_truth(d, {"a": n}, {"a": {}})
        p = d / "pred.json"
        p.write_text(json.dumps({"a": n}))
        receipt = None if LEGACY else sl.commit_predictions(d, p, sha)
        if bad and kind == "predictions":
            p.write_text(json.dumps({"a": n + 1}))
        if bad and kind == "reseal":
            truth = d / "sealed/truth.json"
            truth.write_text(json.dumps({"a": n + 1}))
            (d / "sealed/truth.sha256").write_text(sl.seal_file(truth))
        if LEGACY:
            sl.open_truth(d, p)
        else:
            sl.open_truth(d, p, sha, receipt_sha256=receipt)
        return True
    if kind == "activation":
        record = sl.Record(
            str(n), "VALIDATED", "READY", "UNDER_TEST" if bad else "COMPLETE"
        )
        record.activate()
        return True
    plan, artifact = d / "plan", d / "results"
    plan.write_text(str(n))
    artifact.write_text(str(n + 1))
    sha = sl.seal_file(plan)
    if bad and kind == "digest":
        sha = "z" + sha[1:]
    extra = (
        {}
        if LEGACY
        else {
            "artifact_hashes": {str(artifact): sl.seal_file(artifact)},
            "runtime_guard": sl.enforce(canaries={"probe": lambda: {"fired": False}}),
        }
    )
    card = sl.ClaimCard(
        "result",
        "CONFIRMED",
        str(plan),
        sha,
        "test",
        evidence={"n": n},
        artifacts=[str(artifact)],
        does_not_show=["transfer"],
        stage="screening" if bad and kind == "screening" else "confirmatory",
        **extra,
    )
    if bad and kind in ("prereg", "artifact"):
        (plan if kind == "prereg" else artifact).write_text("changed")
    return card.promotes()


def accepted(kind, n, bad):
    with tempfile.TemporaryDirectory() as name:
        try:
            return check(kind, Path(name), n, bad)
        except (
            sl.GateDoesNotBite,
            sl.PolicyNotAuthorized,
            sl.SealViolation,
            ValueError,
        ):
            return False


def main():
    if sl.__version__ not in ("0.1.0", "0.2.0"):
        raise ValueError("unexpected version")
    rng = random.Random(4217)
    values = rng.sample(range(10000, 10000000), 100)
    rows = []
    for kind in SCENARIOS:
        rows.append(
            [
                kind,
                len(values),
                sum(not accepted(kind, n, True) for n in values),
                sum(not accepted(kind, n, False) for n in values),
            ]
        )
    with Path(f"results/audit-{sl.__version__}.csv").open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["scenario", "pairs", "detected", "false_rejections"])
        writer.writerows(rows)
    print(sl.__version__, sum(r[2] for r in rows), sum(r[3] for r in rows))
    if not LEGACY and any(r[1] != r[2] or r[3] for r in rows):
        raise SystemExit("audit failed")


if __name__ == "__main__":
    main()
