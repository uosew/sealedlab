"""Generate README graphics with python -m benchmarks.overview from the repo root."""

import csv
import json
from pathlib import Path
from statistics import mean

from benchmarks.plots import gray, green, ink, orange, out, plt
from examples.mlx_case import GROUPS, SETS, SOURCE, analyze, judge


def summary():
    fig = plt.figure(figsize=(12, 3.55), facecolor="#102439")
    fig.text(
        0.045,
        0.805,
        "How many invalid runs were blocked?",
        color="white",
        fontsize=22,
        weight="bold",
    )
    fig.text(
        0.045,
        0.675,
        "12 failure scenarios   /   100 seeded variations each   /   1,200 paired clean controls",
        color="#c5d6e8",
        fontsize=13,
    )
    for i, (version, color) in enumerate([("0.1.0", "#a7bbd2"), ("0.2.0", "#4ee1bb")]):
        with (out / f"audit-{version}.csv").open() as f:
            rows = list(csv.DictReader(f))
        total = sum(int(r["pairs"]) for r in rows)
        blocked = sum(int(r["detected"]) for r in rows)
        assert len(rows) == 12 and total == 1200
        assert all(int(r["false_rejections"]) == 0 for r in rows)
        y = 0.48 - 0.18 * i
        ax = fig.add_axes([0.163, y - 0.045, 0.536, 0.085])
        ax.set_axis_off()
        ax.set(xlim=(0, total), ylim=(0, 1))
        ax.barh(0.5, total, 1, color="#28425a")
        ax.barh(0.5, blocked, 1, color=color)
        for x, label in [
            (0.045, f"v{version}"),
            (0.735, f"{blocked:,} / {total:,}"),
            (0.957, f"{blocked / total:.1%}"),
        ]:
            fig.text(
                x,
                y,
                label,
                va="center",
                ha="right" if x > 0.9 else "left",
                color=color,
                fontsize=15,
                weight="bold",
            )
    fig.text(
        0.045,
        0.087,
        "Both versions accepted every clean control. Results apply to these constructed cases.",
        color="white",
        fontsize=12,
    )
    fig.savefig(out / "audit_overview.png", dpi=160)
    plt.close(fig)


def comparison():
    with Path(SOURCE).open() as f:
        values = analyze(csv.DictReader(f))
    card = json.loads((out / "mlx_case.json").read_text())
    assert judge(values) == card["verdict"]
    fig = plt.figure(figsize=(12, 5.25))
    fig.text(
        0.045, 0.885, "One scoring rule across two datasets", weight="bold", fontsize=22
    )
    fig.text(
        0.045,
        0.794,
        "Interval score reduction vs. split conformal   /   Positive values favor mlx-abstain",
        color=gray,
        fontsize=13,
    )
    for i, (k, title) in enumerate(
        zip(SETS, ["M4 thermal data", "Nonlinear simulation"])
    ):
        avg = mean(values[k])
        assert round(avg, 4) == card["evidence"][k + " mean reduction (%)"]
        ax = fig.add_axes([0.15 + i * 0.485, 0.142, 0.32, 0.49])
        ax.set_axis_off()
        ax.set(xlim=(-2, 13), ylim=(5.5, -0.5))
        ax.axvline(0, color="#a4b8c5", lw=1)
        fig.text(0.045 + i * 0.485, 0.674, title, fontsize=15, weight="bold")
        fig.text(
            0.44 + i * 0.485,
            0.674,
            f"{avg:+.2f}% mean",
            ha="right",
            weight="bold",
            fontsize=14,
            color=green if avg > 0 else orange,
        )
        keys = [(m, h) for ds, m, h in GROUPS if ds == k]
        for j, ((model, h), v) in enumerate(zip(keys, values[k])):
            color = green if v > 0 else orange
            ax.text(
                -2.3,
                j,
                f"{model} · {h}",
                va="center",
                ha="right",
                fontsize=12,
                color=ink,
            )
            ax.barh(j, v, 0.48, color=color)
            ax.text(
                max(v, 0) + 0.33,
                j,
                f"{v:+.2f}%",
                va="center",
                fontsize=12,
                color=color,
                weight="bold",
            )
    fig.text(
        0.045,
        0.05,
        "Rows show model and forecast length in steps. Each dataset mean weights all six comparisons equally.",
        color=gray,
        fontsize=11.5,
    )
    fig.savefig(out / "mlx_breakdown.png", dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    summary()
    comparison()
