"""Retrospective screening using the public v0.4.0 benchmark table."""

import csv
import hashlib
import io
import math
from itertools import product
from pathlib import Path

import sealedlab as sl

SOURCE = "examples/data/interval_comparison.csv"
PLAN = "benchmarks/PLAN.md"
SHA = "afd7888b674b7f0f0fa7c96d7dd8203949ea5d44be4c2e8b367a14a3bf86e362"
PLAN_SHA = "395c0109ff99197e8be512305b5399f2862f4456fbb2cf0bcf55b34988e3bec5"
SETS = ("M4", "nonlinear")
GROUPS = list(product(SETS, ("ARX", "MLP16"), ("4", "8", "16")))


def analyze(rows):
    cells = {}
    for row in rows:
        key = tuple(row[k] for k in ("dataset", "model", "horizon", "method"))
        score = float(row["score"])
        if key in cells or not math.isfinite(score) or score <= 0:
            raise ValueError("duplicate or invalid score")
        cells[key] = score
    if set(cells) != {
        group + (method,)
        for group in GROUPS
        for method in ("IID", "Gaussian", "Split", "mlx-abstain")
    }:
        raise ValueError("incomplete or unexpected comparison")
    changes = {k: [] for k in SETS}
    for key in GROUPS:
        changes[key[0]].append(
            100 * (1 - cells[key + ("mlx-abstain",)] / cells[key + ("Split",)])
        )
    return changes


def judge(changes):
    return "PROMISING" if all(sum(changes[k]) > 0 for k in SETS) else "NOT_PROMISING"


def run():
    data = Path(SOURCE).read_bytes()
    if hashlib.sha256(data).hexdigest() != SHA or not sl.verify_file(PLAN, PLAN_SHA):
        raise ValueError("unrecognized table or plan")
    values = analyze(csv.DictReader(io.StringIO(data.decode())))
    suite = sl.MutationSuite(judge, {k: [1] * 6 for k in SETS})
    for key in SETS:
        suite.add(key, lambda v, k=key: {**v, k: [-1] * 6}, expect="NOT_PROMISING")
    result = suite.verdict(values)
    evidence = {}
    for k, v in values.items():
        evidence[k + " mean reduction (%)"] = round(sum(v) / len(v), 4)
        evidence[k + " wins"] = sum(x > 0 for x in v)
    card = sl.ClaimCard(
        "mlx-abstain 0.4.0",
        result,
        PLAN,
        PLAN_SHA,
        "Mean interval score falls versus split conformal in both datasets.",
        stage="screening",
        evidence=evidence,
        artifacts=[SOURCE],
        artifact_hashes={SOURCE: SHA},
        does_not_show=[
            "Prospective validation. The results were public before this analysis.",
            "Independent thermal trials or superiority over adaptive competitors.",
        ],
    )
    card.write("results", "mlx_case")
    print(result, evidence, "promotable", card.promotes())
    return values


if __name__ == "__main__":
    run()
