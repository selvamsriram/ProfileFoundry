#!/usr/bin/env python3
"""Candidate constrained-generation figures for the ProfileFoundry paper."""

from __future__ import annotations

from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Circle, PathPatch
from matplotlib.path import Path as MplPath
import numpy as np

OUT = Path(__file__).resolve().parent

PF_CHARCOAL = "#3C3C46"
PF_GOLD = "#B07D2B"
PF_GREEN = "#3F7D4F"
PF_MAGENTA = "#A8487F"
PF_PURPLE = "#6B5AA6"
PF_RUST = "#A8503A"
PF_BLUE = "#3D6FA3"
PF_MUTED = "#5A6472"
PF_TEAL = "#2F8079"

PF_LIGHT_GOLD = "#F8F1E6"
PF_LIGHT_GREEN = "#EEF4EF"
PF_LIGHT_MAGENTA = "#F6EEF3"
PF_LIGHT_PURPLE = "#F1EFF7"
PF_LIGHT_RUST = "#F7EFEA"
PF_LIGHT_BLUE = "#EDF2F8"
PF_LIGHT_TEAL = "#EEF5F4"
PF_LIGHT_NEUTRAL = "#F6F6F4"


def base_rc() -> None:
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 8,
            "axes.titlesize": 10,
            "axes.labelsize": 8,
            "xtick.labelsize": 7,
            "ytick.labelsize": 7,
            "figure.dpi": 170,
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
            "savefig.bbox": "tight",
            "savefig.pad_inches": 0.03,
        }
    )


def save(fig: plt.Figure, stem: str) -> None:
    fig.savefig(OUT / f"{stem}.pdf", metadata={"Creator": "ProfileFoundry constraint figure candidates"})
    fig.savefig(OUT / f"{stem}.png", dpi=220, metadata={"Creator": "ProfileFoundry constraint figure candidates"})
    plt.close(fig)


def box(
    ax: plt.Axes,
    xy: tuple[float, float],
    wh: tuple[float, float],
    label: str,
    *,
    fc: str = PF_LIGHT_NEUTRAL,
    ec: str = PF_CHARCOAL,
    lw: float = 1.2,
    fontsize: int = 8,
    weight: str = "normal",
    radius: float = 0.035,
    ha: str = "center",
) -> FancyBboxPatch:
    x, y = xy
    w, h = wh
    patch = FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle=f"round,pad=0.012,rounding_size={radius}",
        linewidth=lw,
        facecolor=fc,
        edgecolor=ec,
        zorder=2,
    )
    ax.add_patch(patch)
    ax.text(
        x + (w / 2 if ha == "center" else 0.03),
        y + h / 2,
        label,
        ha=ha,
        va="center",
        fontsize=fontsize,
        color=PF_CHARCOAL,
        fontweight=weight,
        zorder=3,
        linespacing=1.16,
    )
    return patch


def chip(ax: plt.Axes, x: float, y: float, text: str, color: str, *, w: float | None = None) -> None:
    if w is None:
        w = max(0.072, 0.0115 * len(text))
    box(ax, (x, y), (w, 0.052), text, fc="white", ec=color, lw=0.9, fontsize=6.8, radius=0.022)


def arrow(
    ax: plt.Axes,
    start: tuple[float, float],
    end: tuple[float, float],
    *,
    color: str = PF_MUTED,
    lw: float = 1.5,
    style: str = "-",
    rad: float = 0.0,
    alpha: float = 1.0,
) -> None:
    ax.add_patch(
        FancyArrowPatch(
            start,
            end,
            arrowstyle="-|>",
            mutation_scale=10,
            linewidth=lw,
            linestyle=style,
            color=color,
            alpha=alpha,
            shrinkA=3,
            shrinkB=3,
            connectionstyle=f"arc3,rad={rad}",
            zorder=1,
        )
    )


def ribbon(
    ax: plt.Axes,
    start: tuple[float, float],
    end: tuple[float, float],
    *,
    color: str,
    lw: float,
    alpha: float = 0.7,
    style: str = "-",
    bend: float = 0.18,
) -> None:
    sx, sy = start
    ex, ey = end
    mx = (sx + ex) / 2
    verts = [(sx, sy), (mx, sy + bend * (ey - sy)), (mx, ey - bend * (ey - sy)), (ex, ey)]
    path = MplPath(verts, [MplPath.MOVETO, MplPath.CURVE4, MplPath.CURVE4, MplPath.CURVE4])
    patch = PathPatch(path, facecolor="none", edgecolor=color, lw=lw, alpha=alpha, linestyle=style, capstyle="round")
    ax.add_patch(patch)


def setup_canvas(fig_size: tuple[float, float]) -> tuple[plt.Figure, plt.Axes]:
    fig, ax = plt.subplots(figsize=fig_size)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    return fig, ax


def constrained_cascade() -> None:
    base_rc()
    fig, ax = setup_canvas((12.4, 5.2))

    ax.text(0.015, 0.965, "Candidate A: constrained cascade generation", fontsize=13.5, fontweight="bold", color=PF_CHARCOAL)
    ax.text(
        0.015,
        0.925,
        "Generation narrows the valid object space stage by stage; later stages close graph and temporal commitments.",
        fontsize=8.8,
        color=PF_MUTED,
    )

    lanes = [
        ("Inputs", 0.73, PF_LIGHT_GOLD, PF_GOLD),
        ("Constraint cascade", 0.42, PF_LIGHT_TEAL, PF_TEAL),
        ("Evidence", 0.14, PF_LIGHT_PURPLE, PF_PURPLE),
    ]
    for label, y, fc, ec in lanes:
        box(ax, (0.015, y - 0.045), (0.115, 0.09), label, fc=fc, ec=ec, lw=1.0, fontsize=8.2, weight="bold")
        ax.plot([0.145, 0.985], [y, y], color="#D9D6CF", lw=0.8, zorder=0)

    stages = [
        ("Reference\n+ seed", "schema\nlocale marginals\nmanifest hash", PF_LIGHT_GOLD, PF_GOLD),
        ("HouseholdSpec", "composition\nmember slots\nwhole-household select", PF_LIGHT_TEAL, PF_TEAL),
        ("HouseholdHint", "role\nage band\nsex + marital pins\nsurname rules", PF_LIGHT_BLUE, PF_BLUE),
        ("Person\nmaterialization", "age -> education\neducation -> job\njob -> finance\naddress -> IDs", PF_LIGHT_GREEN, PF_GREEN),
        ("Link closure", "family graph\nemployer pool\nshared phone\nemergency contact", PF_LIGHT_RUST, PF_RUST),
        ("Temporal\nbackfill", "marriage date\nmove history\njob history\ncredit events", PF_LIGHT_PURPLE, PF_PURPLE),
        ("Release\n+ audit", "JSONL + parquet\nreplay checks\nvalidation\nleakage screens", PF_LIGHT_MAGENTA, PF_MAGENTA),
    ]
    x0 = 0.165
    gap = 0.018
    w = (0.965 - x0 - gap * (len(stages) - 1)) / len(stages)
    y = 0.42
    centers = []
    for i, (title, detail, fc, ec) in enumerate(stages):
        x = x0 + i * (w + gap)
        box(ax, (x, y - 0.092), (w, 0.184), f"{title}\n\n{detail}", fc=fc, ec=ec, lw=1.25, fontsize=7.1, weight="bold" if i in (0, 6) else "normal")
        centers.append((x + w / 2, y))
        if i > 0:
            arrow(ax, (x - gap + 0.006, y), (x - 0.004, y), color=PF_CHARCOAL, lw=1.4)

    # Input rail.
    for ix, text in enumerate(["global seed", "schema v0.1", "public marginals", "generation date"]):
        chip(ax, 0.18 + ix * 0.13, 0.735, text, [PF_GOLD, PF_CHARCOAL, PF_GREEN, PF_TEAL][ix], w=0.105)
        arrow(ax, (0.232 + ix * 0.13, 0.73), centers[min(ix, 2)], color="#B8A77F", lw=0.8, style=":", alpha=0.8)

    # Evidence rail.
    evidence = [
        ("schema", PF_CHARCOAL),
        ("role/age", PF_TEAL),
        ("cross-field", PF_GREEN),
        ("FK closure", PF_RUST),
        ("event replay", PF_PURPLE),
        ("leakage", PF_MAGENTA),
    ]
    for ix, (text, color) in enumerate(evidence):
        chip(ax, 0.22 + ix * 0.118, 0.125, text, color, w=0.09)
        arrow(ax, centers[min(ix + 1, len(centers) - 1)], (0.265 + ix * 0.118, 0.185), color=color, lw=0.9, style=":", alpha=0.8)

    # Constraint legend.
    box(ax, (0.80, 0.705), (0.17, 0.145), "edge semantics", fc="white", ec="#C9C5BD", lw=0.8, fontsize=7.2, weight="bold")
    ax.plot([0.825, 0.88], [0.787, 0.787], color=PF_CHARCOAL, lw=2)
    ax.text(0.895, 0.787, "stage order", va="center", fontsize=6.8, color=PF_MUTED)
    ax.plot([0.825, 0.88], [0.755, 0.755], color=PF_GREEN, lw=2, linestyle=":")
    ax.text(0.895, 0.755, "constraint evidence", va="center", fontsize=6.8, color=PF_MUTED)
    ax.plot([0.825, 0.88], [0.723, 0.723], color=PF_GOLD, lw=1.2, linestyle=":")
    ax.text(0.895, 0.723, "input condition", va="center", fontsize=6.8, color=PF_MUTED)

    save(fig, "constraint_cascade_candidate")


def constraint_atlas() -> None:
    base_rc()
    fig = plt.figure(figsize=(12.4, 8.2))
    gs = fig.add_gridspec(2, 2, hspace=0.34, wspace=0.24)
    fig.suptitle("Candidate B: constraint atlas", x=0.015, y=0.985, ha="left", fontsize=13.5, fontweight="bold", color=PF_CHARCOAL)
    fig.text(0.015, 0.958, "Examples of hard gates, weighted paths, and replay closure used during generation.", fontsize=8.4, color=PF_MUTED)

    # Panel 1: age-conditioned gates/probabilities.
    ax = fig.add_subplot(gs[0, 0])
    ages = ["18", "22", "25", "35", "45", "60", "70"]
    rows = ["Bachelor\neligible", "Master\neligible", "Doctorate\neligible", "Married\npossible", "Cohabiting\nweight", "Widowed\nweight", "Credit file\nprob."]
    values = np.array(
        [
            [0, 1, 1, 1, 1, 1, 1],
            [0, 1, 1, 1, 1, 1, 1],
            [0, 0, 1, 1, 1, 1, 1],
            [1, 1, 1, 1, 1, 1, 1],
            [1.0, 1.0, 1.0, 0.40, 0.10, 0.0, 0.0],
            [0.0, 0.0, 0.05, 0.05, 1.0, 1.0, 1.0],
            [0.0, 0.48, 0.76, 0.95, 0.98, 0.96, 0.96],
        ]
    )
    cmap = plt.matplotlib.colors.LinearSegmentedColormap.from_list("pf_prob", ["#FFFFFF", PF_LIGHT_GOLD, PF_GOLD, PF_GREEN])
    im = ax.imshow(values, vmin=0, vmax=1, cmap=cmap, aspect="auto")
    ax.set_xticks(range(len(ages)), ages)
    ax.set_yticks(range(len(rows)), rows)
    ax.set_title("A. Age gates and downweighted outliers", loc="left", color=PF_CHARCOAL, fontweight="bold")
    ax.tick_params(length=0)
    for i in range(values.shape[0]):
        for j in range(values.shape[1]):
            v = values[i, j]
            label = "0" if v == 0 else "1" if v == 1 else f"{v:.2f}"
            ax.text(j, i, label, ha="center", va="center", fontsize=7, color=PF_CHARCOAL)
    cbar = fig.colorbar(im, ax=ax, fraction=0.035, pad=0.02)
    cbar.set_label("relative allowance / probability", fontsize=7)
    ax.text(0.0, -0.12, "Values summarize implemented gates/weights, not fitted causal effects.", transform=ax.transAxes, fontsize=7, color=PF_MUTED)

    # Panel 2: household to family graph.
    ax = fig.add_subplot(gs[0, 1])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.set_title("B. Household composition becomes role and family constraints", loc="left", color=PF_CHARCOAL, fontweight="bold")
    left = [("couple_with_children", 0.78, PF_TEAL), ("single_parent_with_children", 0.58, PF_RUST), ("cohabiting_no_children", 0.38, PF_BLUE), ("multigenerational", 0.18, PF_PURPLE)]
    mid = [("head", 0.78), ("spouse/partner", 0.61), ("adult child", 0.44), ("grandparent", 0.27)]
    right = [("spouse edge", 0.75, PF_BLUE), ("parent-child edge", 0.55, PF_GREEN), ("sibling edge", 0.38, PF_TEAL), ("emergency contact", 0.21, PF_GOLD)]
    for text, y, color in left:
        box(ax, (0.02, y - 0.045), (0.24, 0.09), text, fc="white", ec=color, lw=1.1, fontsize=7.4)
    for text, y in mid:
        box(ax, (0.40, y - 0.04), (0.17, 0.08), text, fc=PF_LIGHT_NEUTRAL, ec=PF_CHARCOAL, lw=0.8, fontsize=7.2)
    for text, y, color in right:
        box(ax, (0.72, y - 0.04), (0.22, 0.08), text, fc="white", ec=color, lw=1.0, fontsize=7.2)
    flows = [
        ((0.26, 0.78), (0.40, 0.78), PF_TEAL, 5),
        ((0.26, 0.78), (0.40, 0.61), PF_TEAL, 4),
        ((0.26, 0.78), (0.40, 0.44), PF_TEAL, 3),
        ((0.26, 0.58), (0.40, 0.78), PF_RUST, 4),
        ((0.26, 0.58), (0.40, 0.44), PF_RUST, 3),
        ((0.26, 0.38), (0.40, 0.61), PF_BLUE, 4),
        ((0.26, 0.18), (0.40, 0.27), PF_PURPLE, 3),
        ((0.57, 0.78), (0.72, 0.55), PF_GREEN, 4),
        ((0.57, 0.61), (0.72, 0.75), PF_BLUE, 4),
        ((0.57, 0.44), (0.72, 0.38), PF_TEAL, 3),
        ((0.57, 0.27), (0.72, 0.55), PF_PURPLE, 2),
        ((0.57, 0.78), (0.72, 0.21), PF_GOLD, 2),
    ]
    for s, e, c, lw in flows:
        ribbon(ax, s, e, color=c, lw=lw, alpha=0.35)

    # Panel 3: education to career paths.
    ax = fig.add_subplot(gs[1, 0])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.set_title("C. Education gates and weights career paths", loc="left", color=PF_CHARCOAL, fontweight="bold")
    edu_nodes = [("High school", 0.78, PF_GOLD), ("Vocational/\nDiploma", 0.60, PF_TEAL), ("Bachelor", 0.42, PF_GREEN), ("Master", 0.25, PF_BLUE), ("Doctorate", 0.10, PF_PURPLE)]
    tier_nodes = [("Entry /\nService", 0.82, PF_GOLD), ("Skilled trades /\nTechnical", 0.64, PF_TEAL), ("Professional /\nAnalyst", 0.45, PF_GREEN), ("High professional /\nSpecialized", 0.25, PF_BLUE), ("Management /\nExecutive", 0.09, PF_PURPLE)]
    for text, y, color in edu_nodes:
        box(ax, (0.03, y - 0.045), (0.22, 0.09), text, fc="white", ec=color, lw=1.0, fontsize=7.2)
    for text, y, color in tier_nodes:
        box(ax, (0.70, y - 0.045), (0.25, 0.09), text, fc="white", ec=color, lw=1.0, fontsize=7.2)
    career_flows = [
        (0.78, 0.82, PF_GOLD, 6, "-"),
        (0.60, 0.64, PF_TEAL, 6, "-"),
        (0.42, 0.45, PF_GREEN, 7, "-"),
        (0.42, 0.09, PF_PURPLE, 3, "-"),
        (0.25, 0.25, PF_BLUE, 5, "-"),
        (0.10, 0.25, PF_BLUE, 4, "-"),
        (0.25, 0.82, PF_MAGENTA, 1.2, (0, (2, 2))),
        (0.10, 0.82, PF_MAGENTA, 0.8, (0, (2, 2))),
    ]
    for sy, ey, color, lw, style in career_flows:
        ribbon(ax, (0.25, sy), (0.70, ey), color=color, lw=lw, alpha=0.38 if style == "-" else 0.8, style=style)
    ax.text(0.32, 0.93, "thin dotted = rare but allowed\nhard gates remove impossible paths", fontsize=7, color=PF_MUTED)

    # Panel 4: snapshot to replay.
    ax = fig.add_subplot(gs[1, 1])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.set_title("D. Finalized snapshots are replayed into timelines", loc="left", color=PF_CHARCOAL, fontweight="bold")
    box(ax, (0.04, 0.64), (0.26, 0.19), "final snapshot\n\ncurrent address\ncurrent employer\nspouse/family\ncredit score", fc=PF_LIGHT_GREEN, ec=PF_GREEN, lw=1.1, fontsize=7.2, weight="bold")
    box(ax, (0.39, 0.64), (0.24, 0.19), "temporal backfill\n\nmove events\njob_change events\nmarriage/divorce\ncredit events", fc=PF_LIGHT_PURPLE, ec=PF_PURPLE, lw=1.1, fontsize=7.2, weight="bold")
    box(ax, (0.72, 0.64), (0.23, 0.19), "canonical histories\n\naddresses[]\nemployment[]\nevents[]\nrelationships", fc=PF_LIGHT_BLUE, ec=PF_BLUE, lw=1.1, fontsize=7.2, weight="bold")
    arrow(ax, (0.30, 0.735), (0.39, 0.735), color=PF_CHARCOAL, lw=1.5)
    arrow(ax, (0.63, 0.735), (0.72, 0.735), color=PF_CHARCOAL, lw=1.5)
    checks = [
        ("latest move = current address", 0.43, PF_TEAL),
        ("latest job = current employment", 0.34, PF_GREEN),
        ("spouse pair shares marriage date", 0.25, PF_PURPLE),
        ("former partner gets dated events", 0.16, PF_RUST),
    ]
    for text, y, color in checks:
        chip(ax, 0.16, y, text, color, w=0.32)
        arrow(ax, (0.48, y + 0.025), (0.73, y + 0.025), color=color, lw=1.0, style=":", alpha=0.9)
    box(ax, (0.72, 0.22), (0.23, 0.14), "replay validator\n\ncovered fields agree\nwith event history", fc="white", ec=PF_MAGENTA, lw=1.1, fontsize=7.3, weight="bold")
    arrow(ax, (0.84, 0.64), (0.84, 0.36), color=PF_MAGENTA, lw=1.2, style=":")

    save(fig, "constraint_atlas_candidate")


def hard_soft_outliers() -> None:
    base_rc()
    fig, ax = setup_canvas((12.0, 5.0))
    ax.text(0.02, 0.955, "Candidate C: hard gates, soft outliers, common paths", fontsize=13.5, fontweight="bold", color=PF_CHARCOAL)
    ax.text(0.02, 0.915, "The generator keeps rare-but-plausible outcomes while blocking contradictions.", fontsize=8.8, color=PF_MUTED)

    cols = [
        ("Hard gate", "impossible under current constraints", PF_RUST, PF_LIGHT_RUST),
        ("Soft outlier", "allowed with reduced weight", PF_MAGENTA, PF_LIGHT_MAGENTA),
        ("Common path", "weighted toward frequent cases", PF_GREEN, PF_LIGHT_GREEN),
    ]
    x_positions = [0.055, 0.37, 0.685]
    examples = [
        [
            ("under 18 profile", "blocked in v1.0 adult-only release"),
            ("Doctorate before 25", "education level removed by age gate"),
            ("marriage before legal age", "marital status forced to Single"),
            ("job before eligible age/education", "title removed from candidate set"),
        ],
        [
            ("widowed under 40", "weight multiplied by 0.05"),
            ("cohabiting after 45", "weight reduced; zero after 55"),
            ("Master/Doctorate -> entry work", "overqualified path at 0.01x"),
            ("no current job with credit", "lower-skewed, still possible"),
        ],
        [
            ("spouse age gap near 0-3", "triangular sample centered on head age"),
            ("Bachelor -> professional", "eligible high-weight path"),
            ("older adult with prior moves", "0-3 move events by age/history"),
            ("salary -> finance tier", "job-percentile weighted tier"),
        ],
    ]
    for x, (title, subtitle, color, fill), exs in zip(x_positions, cols, examples):
        box(ax, (x, 0.79), (0.26, 0.09), title, fc=fill, ec=color, lw=1.3, fontsize=9.5, weight="bold")
        ax.text(x + 0.13, 0.765, subtitle, ha="center", va="top", fontsize=7.1, color=PF_MUTED)
        for i, (head, detail) in enumerate(exs):
            y = 0.61 - i * 0.135
            box(ax, (x, y), (0.26, 0.088), f"{head}\n{detail}", fc="white", ec=color, lw=0.95, fontsize=7.0)
        # Style sample.
        y0 = 0.095
        if title == "Hard gate":
            ax.plot([x + 0.05, x + 0.21], [y0, y0], color=color, lw=2.2)
            ax.text(x + 0.13, y0 + 0.035, "blocked", ha="center", fontsize=7, color=color, fontweight="bold")
            ax.plot([x + 0.115, x + 0.145], [y0 - 0.018, y0 + 0.018], color=color, lw=2)
            ax.plot([x + 0.145, x + 0.115], [y0 - 0.018, y0 + 0.018], color=color, lw=2)
        elif title == "Soft outlier":
            ax.plot([x + 0.05, x + 0.21], [y0, y0], color=color, lw=1.3, linestyle=(0, (2, 2)))
            ax.text(x + 0.13, y0 + 0.035, "thin dotted", ha="center", fontsize=7, color=color, fontweight="bold")
        else:
            ax.plot([x + 0.05, x + 0.21], [y0, y0], color=color, lw=5, alpha=0.65)
            ax.text(x + 0.13, y0 + 0.04, "thick ribbon", ha="center", fontsize=7, color=color, fontweight="bold")

    save(fig, "constraint_outlier_policy_candidate")


def household_storyboard() -> None:
    base_rc()
    fig, ax = setup_canvas((12.4, 5.8))
    ax.text(0.02, 0.96, "Candidate D: one household materialization storyboard", fontsize=13.5, fontweight="bold", color=PF_CHARCOAL)
    ax.text(0.02, 0.92, "Illustrative path from a weighted household type to a closed family graph and replayable events.", fontsize=8.8, color=PF_MUTED)

    steps = [
        ("1. sample composition", "couple_with_children\nfrom locale household shares", PF_LIGHT_TEAL, PF_TEAL),
        ("2. create slots", "head: 44-72\nspouse: 42-72\nadult child: 18-28", PF_LIGHT_BLUE, PF_BLUE),
        ("3. propagate hints", "shared address\nsurname convention\nmarital pins\navoid duplicate names", PF_LIGHT_GOLD, PF_GOLD),
        ("4. materialize persons", "age -> education\neducation -> job\njob -> finance\naddress -> IDs", PF_LIGHT_GREEN, PF_GREEN),
        ("5. close links", "spouse edge\nparent-child edge\nshared employer chance\nemergency contact", PF_LIGHT_RUST, PF_RUST),
        ("6. replay events", "shared marriage date\nmove/job histories\ncurrent snapshot agrees", PF_LIGHT_PURPLE, PF_PURPLE),
    ]
    x0 = 0.030
    w = 0.141
    gap = 0.016
    for i, (title, detail, fc, ec) in enumerate(steps):
        x = x0 + i * (w + gap)
        box(ax, (x, 0.66), (w, 0.17), f"{title}\n\n{detail}", fc=fc, ec=ec, lw=1.2, fontsize=7.0, weight="bold")
        if i > 0:
            arrow(ax, (x - gap + 0.005, 0.745), (x - 0.004, 0.745), color=PF_CHARCOAL, lw=1.2)

    # Household mini graph.
    people = {
        "head": (0.24, 0.39, PF_TEAL),
        "spouse": (0.42, 0.39, PF_BLUE),
        "adult child": (0.33, 0.19, PF_GREEN),
    }
    for label, (x, y, color) in people.items():
        ax.add_patch(Circle((x, y), 0.048, facecolor="white", edgecolor=color, lw=1.4))
        ax.text(x, y, label, ha="center", va="center", fontsize=7, color=PF_CHARCOAL)
    ax.plot([0.288, 0.372], [0.39, 0.39], color=PF_BLUE, lw=2.0)
    ax.text(0.33, 0.425, "spouse", ha="center", fontsize=7, color=PF_BLUE)
    ax.plot([0.255, 0.33], [0.35, 0.238], color=PF_GREEN, lw=1.8)
    ax.plot([0.405, 0.33], [0.35, 0.238], color=PF_GREEN, lw=1.8)
    ax.text(0.215, 0.275, "parent-child\nage feasible", ha="center", fontsize=7, color=PF_GREEN)

    # Timeline mini.
    x_start, x_end = 0.58, 0.93
    y = 0.32
    ax.plot([x_start, x_end], [y, y], color=PF_CHARCOAL, lw=1.3)
    timeline = [
        ("birth", 0.58, PF_MUTED),
        ("education", 0.66, PF_GOLD),
        ("marriage", 0.74, PF_PURPLE),
        ("move", 0.82, PF_TEAL),
        ("job", 0.90, PF_GREEN),
    ]
    for label, x, color in timeline:
        ax.add_patch(Circle((x, y), 0.014, facecolor=color, edgecolor="white", lw=0.8, zorder=3))
        ax.text(x, y - 0.055, label, ha="center", fontsize=7, color=color, fontweight="bold" if label in {"marriage", "job"} else "normal")
    box(ax, (0.56, 0.43), (0.39, 0.10), "same finalized snapshot creates family edges and event dates;\nreplay validator checks that histories reconstruct current state", fc="white", ec=PF_PURPLE, lw=1.0, fontsize=7.4)
    arrow(ax, (0.755, 0.43), (0.755, 0.35), color=PF_PURPLE, lw=1.0, style=":")

    save(fig, "household_storyboard_candidate")


def main() -> None:
    constrained_cascade()
    constraint_atlas()
    hard_soft_outliers()
    household_storyboard()


if __name__ == "__main__":
    main()
