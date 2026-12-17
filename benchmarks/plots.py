"""Generate figures from the saved evidence, without changing the audit."""

import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

out = Path("results")
ink, gray, green, orange = "#142d47", "#56697c", "#047961", "#bb4821"
plt.rcParams.update(
    {
        "text.color": ink,
        "font.size": 12,
        "ytick.color": gray,
        "xtick.color": gray,
        "xtick.major.size": 0,
        "ytick.major.size": 0,
        "ytick.major.pad": 10,
    }
)
labels = [
    "Constant verdict",
    "Duplicate mutation",
    "Invalid SHA-256",
    "Edited preregistration",
    "Edited artifact",
    "Missing canary",
    "Edited ledger tail",
    "Truncated ledger",
    "Edited predictions",
    "Replaced truth + hash",
    "Screening as confirmation",
    "Incomplete evidence",
]


def canvas(title, note, h):
    fig = plt.figure(figsize=(12, h))
    fig.text(0.05, 0.91, title, weight="bold", fontsize=21)
    fig.text(0.05, 0.82 if h < 5 else 0.85, note, fontsize=12, color=gray)
    return fig


def audit():
    fig = canvas(
        "Which failures did each version catch?",
        "100 paired trials per scenario   /   Bars show invalid runs blocked   /   Same inputs for both versions",
        7,
    )
    ax = fig.add_axes([0.29, 0.105, 0.62, 0.65])
    ax.set(
        yticks=range(12),
        yticklabels=labels,
        xticks=[],
        xlim=(0, 108),
        ylim=(11.6, -0.6),
    )
    ax.spines[:].set_visible(False)
    for version, offset, color, x in [
        ("0.1.0", -0.165, gray, 0.29),
        ("0.2.0", 0.165, green, 0.61),
    ]:
        with (out / f"audit-{version}.csv").open() as f:
            rows = list(csv.DictReader(f))
        assert len(rows) == len(labels)
        for i, r in enumerate(rows):
            n = int(r["detected"])
            ax.barh(i + offset, 100, color="#edf2f6", height=0.26)
            ax.barh(i + offset, n, color=color, height=0.26)
            ax.text(
                102,
                i + offset,
                str(n),
                va="center",
                fontsize=10,
                color=color,
                weight="bold",
            )
        fig.text(
            x,
            0.79,
            f"v{version}    {sum(int(r['detected']) for r in rows):,} / 1,200",
            color=color,
            weight="bold",
            fontsize=14,
        )
    fig.text(
        0.05,
        0.035,
        "Default legacy workflow vs. explicit commitments in v0.2.0. These are constructed cases.",
        color=gray,
    )
    fig.savefig(out / "audit.png", dpi=160)
    plt.close(fig)


def real():
    evidence = json.loads((out / "mlx_case.json").read_text())["evidence"]
    fig = canvas(
        "One claim, two different outcomes",
        "mlx-abstain   /   Mean interval score reduction vs. split conformal   /   Positive favors mlx-abstain",
        4,
    )
    ax = fig.add_axes([0.25, 0.25, 0.68, 0.44])
    ax.spines[:].set_visible(False)
    ax.set(
        yticks=[1, 0],
        yticklabels=["Thermal · M4", "Nonlinear simulation"],
        xticks=[],
        xlim=(-2, 10),
    )
    ax.axvline(0, color=gray, lw=1)
    for y, k in [(1, "M4"), (0, "nonlinear")]:
        v = evidence[k + " mean reduction (%)"]
        color = green if v > 0 else orange
        ax.barh(y, v, height=0.48, color=color)
        ax.text(
            max(v, 0) + 0.18,
            y,
            f"{v:+.2f}%   ·   {evidence[k + ' wins']}/6 wins",
            va="center",
            weight="bold",
            color=color,
        )
    fig.text(
        0.05,
        0.09,
        "Screening rule    /    Require a positive mean on both datasets. The observed result fails this rule.",
        color=ink,
    )
    fig.savefig(out / "mlx_case.png", dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    audit()
    real()
