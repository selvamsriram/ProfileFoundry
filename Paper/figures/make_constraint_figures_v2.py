#!/usr/bin/env python3
"""Cleaner candidate figures for ProfileFoundry constrained generation."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch, PathPatch, Rectangle
from matplotlib.path import Path as MplPath
from matplotlib.colors import ListedColormap
import numpy as np

OUT = Path(__file__).resolve().parent

CHARCOAL = "#3C3C46"
GOLD = "#B07D2B"
GREEN = "#3F7D4F"
MAGENTA = "#A8487F"
PURPLE = "#6B5AA6"
RUST = "#A8503A"
BLUE = "#3D6FA3"
MUTED = "#5A6472"
TEAL = "#2F8079"

LIGHT_GOLD = "#F8F1E6"
LIGHT_GREEN = "#EEF4EF"
LIGHT_MAGENTA = "#F6EEF3"
LIGHT_PURPLE = "#F1EFF7"
LIGHT_RUST = "#F7EFEA"
LIGHT_BLUE = "#EDF2F8"
LIGHT_TEAL = "#EEF5F4"
LIGHT_NEUTRAL = "#F6F6F4"


def rc() -> None:
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 8,
            "axes.titlesize": 9.5,
            "axes.labelsize": 8,
            "xtick.labelsize": 7,
            "ytick.labelsize": 7,
            "figure.dpi": 170,
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
            "savefig.bbox": "tight",
            "savefig.pad_inches": 0.035,
        }
    )


def save(fig: plt.Figure, stem: str) -> None:
    fig.savefig(OUT / f"{stem}.pdf", metadata={"Creator": "ProfileFoundry clean constraint figures"})
    fig.savefig(OUT / f"{stem}.png", dpi=240, metadata={"Creator": "ProfileFoundry clean constraint figures"})
    plt.close(fig)


def rounded(
    ax: plt.Axes,
    x: float,
    y: float,
    w: float,
    h: float,
    text: str,
    *,
    fc: str,
    ec: str,
    fs: float = 7.2,
    weight: str = "normal",
    lw: float = 1.0,
    radius: float = 0.02,
) -> None:
    patch = FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle=f"round,pad=0.01,rounding_size={radius}",
        facecolor=fc,
        edgecolor=ec,
        linewidth=lw,
    )
    ax.add_patch(patch)
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, color=CHARCOAL, fontweight=weight)


def arrow(ax: plt.Axes, x1: float, y1: float, x2: float, y2: float, *, color: str = MUTED, lw: float = 1.2, ls: str = "-") -> None:
    ax.add_patch(
        FancyArrowPatch(
            (x1, y1),
            (x2, y2),
            arrowstyle="-|>",
            mutation_scale=9,
            linewidth=lw,
            linestyle=ls,
            color=color,
            shrinkA=2,
            shrinkB=2,
        )
    )


def ribbon(ax: plt.Axes, start: tuple[float, float], end: tuple[float, float], color: str, lw: float, *, alpha: float = 0.34, ls: str = "-") -> None:
    sx, sy = start
    ex, ey = end
    mx = (sx + ex) / 2
    path = MplPath(
        [(sx, sy), (mx, sy), (mx, ey), (ex, ey)],
        [MplPath.MOVETO, MplPath.CURVE4, MplPath.CURVE4, MplPath.CURVE4],
    )
    ax.add_patch(PathPatch(path, fill=False, edgecolor=color, linewidth=lw, alpha=alpha, linestyle=ls, capstyle="round"))


def clean_cascade() -> None:
    rc()
    fig, ax = plt.subplots(figsize=(11.6, 3.2))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    ax.text(0.018, 0.94, "Constrained generation cascade", fontsize=13, color=CHARCOAL, fontweight="bold")
    ax.text(0.018, 0.885, "Stages narrow valid choices; audits verify the realized object.", fontsize=8.5, color=MUTED)

    stages = [
        ("1", "Reference", GOLD, LIGHT_GOLD, ["schema", "marginals"]),
        ("2", "Household", TEAL, LIGHT_TEAL, ["composition", "whole rows"]),
        ("3", "Slots", BLUE, LIGHT_BLUE, ["age band", "role pins", "surname"]),
        ("4", "Person", GREEN, LIGHT_GREEN, ["age->edu", "edu->job", "job->finance"]),
        ("5", "Links", RUST, LIGHT_RUST, ["family", "employer", "contact"]),
        ("6", "Events", PURPLE, LIGHT_PURPLE, ["marriage", "moves", "jobs"]),
        ("7", "Audit", MAGENTA, LIGHT_MAGENTA, ["replay", "validation", "leakage"]),
    ]

    xs = np.linspace(0.075, 0.925, len(stages))
    y = 0.56
    r = 0.056
    for i, (num, label, color, fill, chips) in enumerate(stages):
        ax.add_patch(Circle((xs[i], y), r, facecolor=fill, edgecolor=color, linewidth=1.7))
        ax.text(xs[i], y + 0.014, num, ha="center", va="center", fontsize=9, color=color, fontweight="bold")
        ax.text(xs[i], y - 0.035, label, ha="center", va="center", fontsize=7.3, color=CHARCOAL, fontweight="bold")
        if i > 0:
            arrow(ax, xs[i - 1] + r + 0.01, y, xs[i] - r - 0.01, y, color=CHARCOAL, lw=1.25)
        chip_w = 0.085
        chip_h = 0.042
        start = xs[i] - chip_w * len(chips) / 2 - 0.006 * (len(chips) - 1) / 2
        for j, chip in enumerate(chips):
            rounded(ax, start + j * (chip_w + 0.006), 0.28 - 0.055 * (j % 2), chip_w, chip_h, chip, fc="white", ec=color, fs=6.3, lw=0.75, radius=0.013)
            arrow(ax, xs[i], y - r, start + j * (chip_w + 0.006) + chip_w / 2, 0.323 - 0.055 * (j % 2), color=color, lw=0.75, ls=":")

    # Compact semantics legend.
    ax.plot([0.05, 0.11], [0.105, 0.105], color=CHARCOAL, lw=1.7)
    ax.text(0.12, 0.105, "materialization order", va="center", fontsize=7, color=MUTED)
    ax.plot([0.33, 0.39], [0.105, 0.105], color=GREEN, lw=1.2, linestyle=":")
    ax.text(0.40, 0.105, "constraint carried forward", va="center", fontsize=7, color=MUTED)
    ax.plot([0.64, 0.70], [0.105, 0.105], color=MAGENTA, lw=3.2, alpha=0.45)
    ax.text(0.71, 0.105, "evidence attached to release", va="center", fontsize=7, color=MUTED)

    save(fig, "constraint_cascade_clean_candidate")


def clean_atlas() -> None:
    rc()
    fig = plt.figure(figsize=(11.6, 6.0))
    gs = fig.add_gridspec(2, 2, height_ratios=[1.04, 0.96], hspace=0.36, wspace=0.25)
    fig.text(0.015, 0.97, "Constraint atlas", fontsize=13, color=CHARCOAL, fontweight="bold")
    fig.text(0.015, 0.935, "Hard gates, soft outliers, and common paths shown without encoding prose inside the diagram.", fontsize=8.4, color=MUTED)

    # A. Age x outcome map.
    ax = fig.add_subplot(gs[0, 0])
    ages = ["18", "22", "25", "35", "45", "60", "70"]
    rows = ["Bachelor", "Master", "Doctorate", "Cohabiting", "Widowed", "Credit file"]
    # 0 blocked, 1 soft/rare/downweighted, 2 common/allowed.
    states = np.array(
        [
            [0, 2, 2, 2, 2, 2, 2],
            [0, 2, 2, 2, 2, 2, 2],
            [0, 0, 2, 2, 2, 2, 2],
            [2, 2, 2, 1, 1, 0, 0],
            [0, 0, 1, 1, 2, 2, 2],
            [0, 1, 1, 2, 2, 2, 2],
        ]
    )
    cmap = ListedColormap(["#FFFFFF", LIGHT_GOLD, LIGHT_GREEN])
    ax.imshow(states, cmap=cmap, vmin=0, vmax=2, aspect="auto")
    ax.set_xticks(range(len(ages)), ages)
    ax.set_yticks(range(len(rows)), rows)
    ax.set_title("A. Age gates", loc="left", color=CHARCOAL, fontweight="bold")
    ax.tick_params(length=0)
    for i in range(states.shape[0] + 1):
        ax.axhline(i - 0.5, color="#D7D3CB", lw=0.7)
    for j in range(states.shape[1] + 1):
        ax.axvline(j - 0.5, color="#D7D3CB", lw=0.7)
    for i in range(states.shape[0]):
        for j in range(states.shape[1]):
            if states[i, j] == 0:
                ax.text(j, i, "x", ha="center", va="center", fontsize=8, color=RUST, fontweight="bold")
            elif states[i, j] == 1:
                ax.text(j, i, ".", ha="center", va="center", fontsize=13, color=GOLD, fontweight="bold")
    legend_y = -0.18
    for k, (lab, col, mark) in enumerate([("blocked", "#FFFFFF", "x"), ("downweighted", LIGHT_GOLD, "."), ("allowed", LIGHT_GREEN, "")]):
        x = 0.02 + k * 0.27
        ax.add_patch(Rectangle((x, legend_y), 0.05, 0.06, transform=ax.transAxes, facecolor=col, edgecolor="#BDB8AF", clip_on=False))
        if mark:
            ax.text(x + 0.025, legend_y + 0.03, mark, transform=ax.transAxes, ha="center", va="center", fontsize=8, color=RUST if mark == "x" else GOLD, fontweight="bold", clip_on=False)
        ax.text(x + 0.06, legend_y + 0.03, lab, transform=ax.transAxes, va="center", fontsize=7, color=MUTED)

    # B. Education -> career ribbons.
    ax = fig.add_subplot(gs[0, 1])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.set_title("B. Education -> career", loc="left", color=CHARCOAL, fontweight="bold")
    left = [("High school", 0.76, GOLD), ("Voc/Diploma", 0.58, TEAL), ("Bachelor", 0.40, GREEN), ("Master", 0.23, BLUE), ("Doctorate", 0.08, PURPLE)]
    right = [("Entry", 0.80, GOLD), ("Trades", 0.62, TEAL), ("Professional", 0.43, GREEN), ("Specialized", 0.24, BLUE), ("Management", 0.08, PURPLE)]
    for label, y, color in left:
        rounded(ax, 0.03, y - 0.035, 0.18, 0.07, label, fc="white", ec=color, fs=7.0, lw=1.0, radius=0.018)
    for label, y, color in right:
        rounded(ax, 0.77, y - 0.035, 0.18, 0.07, label, fc="white", ec=color, fs=7.0, lw=1.0, radius=0.018)
    for sy, ey, color, lw in [
        (0.76, 0.80, GOLD, 6),
        (0.58, 0.62, TEAL, 7),
        (0.40, 0.43, GREEN, 8),
        (0.23, 0.24, BLUE, 5.5),
        (0.08, 0.24, BLUE, 4),
        (0.40, 0.08, PURPLE, 3.2),
    ]:
        ribbon(ax, (0.21, sy), (0.77, ey), color, lw)
    for sy in [0.23, 0.08]:
        ribbon(ax, (0.21, sy), (0.77, 0.80), MAGENTA, 1.15, alpha=0.85, ls=(0, (2, 2)))
    ax.plot([0.42, 0.50], [0.93, 0.93], color=MAGENTA, lw=1.2, linestyle=(0, (2, 2)))
    ax.text(0.515, 0.93, "rare allowed path", va="center", fontsize=7, color=MUTED)

    # C. Household closure.
    ax = fig.add_subplot(gs[1, 0])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.set_title("C. Household -> family graph", loc="left", color=CHARCOAL, fontweight="bold")
    rounded(ax, 0.04, 0.68, 0.23, 0.08, "household type", fc=LIGHT_TEAL, ec=TEAL, fs=7.2, weight="bold")
    rounded(ax, 0.04, 0.48, 0.23, 0.08, "role slots", fc=LIGHT_BLUE, ec=BLUE, fs=7.2, weight="bold")
    rounded(ax, 0.04, 0.28, 0.23, 0.08, "slot pins", fc=LIGHT_GOLD, ec=GOLD, fs=7.2, weight="bold")
    arrow(ax, 0.155, 0.68, 0.155, 0.56, color=TEAL, lw=1.2)
    arrow(ax, 0.155, 0.48, 0.155, 0.36, color=BLUE, lw=1.2)
    nodes = {"head": (0.52, 0.61, TEAL), "spouse": (0.74, 0.61, BLUE), "adult child": (0.63, 0.34, GREEN)}
    for label, (x, y, color) in nodes.items():
        ax.add_patch(Circle((x, y), 0.052, facecolor="white", edgecolor=color, linewidth=1.4))
        ax.text(x, y, label, ha="center", va="center", fontsize=7, color=CHARCOAL)
    ax.plot([0.572, 0.688], [0.61, 0.61], color=BLUE, lw=2.0)
    ax.plot([0.535, 0.63], [0.565, 0.392], color=GREEN, lw=1.8)
    ax.plot([0.725, 0.63], [0.565, 0.392], color=GREEN, lw=1.8)
    rounded(ax, 0.78, 0.30, 0.16, 0.08, "closed edges", fc=LIGHT_GREEN, ec=GREEN, fs=7.0, weight="bold")
    arrow(ax, 0.68, 0.34, 0.78, 0.34, color=GREEN, lw=1.2)

    # D. Replay closure.
    ax = fig.add_subplot(gs[1, 1])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.set_title("D. Snapshot -> replay", loc="left", color=CHARCOAL, fontweight="bold")
    for x, label, color, fill in [(0.18, "snapshot", GREEN, LIGHT_GREEN), (0.50, "events", PURPLE, LIGHT_PURPLE), (0.82, "history", BLUE, LIGHT_BLUE)]:
        ax.add_patch(Circle((x, 0.60), 0.07, facecolor=fill, edgecolor=color, linewidth=1.5))
        ax.text(x, 0.60, label, ha="center", va="center", fontsize=7.2, color=CHARCOAL, fontweight="bold")
    arrow(ax, 0.25, 0.60, 0.43, 0.60, color=CHARCOAL, lw=1.3)
    arrow(ax, 0.57, 0.60, 0.75, 0.60, color=CHARCOAL, lw=1.3)
    for k, (label, color) in enumerate([("move", TEAL), ("job", GREEN), ("marriage", PURPLE), ("credit", GOLD)]):
        x = 0.30 + k * 0.12
        ax.add_patch(Circle((x, 0.31), 0.017, facecolor=color, edgecolor="white", linewidth=0.8))
        ax.text(x, 0.25, label, ha="center", fontsize=6.8, color=color, fontweight="bold" if label in {"job", "marriage"} else "normal")
    rounded(ax, 0.70, 0.23, 0.22, 0.08, "replay check", fc="white", ec=MAGENTA, fs=7.0, weight="bold")
    arrow(ax, 0.59, 0.31, 0.70, 0.27, color=MAGENTA, lw=1.0, ls=":")

    save(fig, "constraint_atlas_clean_candidate")


def clean_policy_strip() -> None:
    rc()
    fig, ax = plt.subplots(figsize=(11.2, 2.45))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.text(0.02, 0.88, "Constraint policy", fontsize=13, fontweight="bold", color=CHARCOAL)
    ax.text(0.02, 0.78, "ProfileFoundry mixes hard feasibility gates with weighted sampling, preserving rare plausible cases.", fontsize=8.3, color=MUTED)

    cols = [
        ("hard gate", "remove contradiction", RUST, LIGHT_RUST, ["under-18 profile", "Doctorate before 25", "job before credentials"]),
        ("soft outlier", "downweight rare cases", MAGENTA, LIGHT_MAGENTA, ["widowed under 40", "cohabiting after 45", "PhD -> entry work"]),
        ("common path", "sample high-likelihood", GREEN, LIGHT_GREEN, ["near-age spouse", "Bachelor -> professional", "older adult moves"]),
    ]
    for i, (title, sub, color, fill, examples) in enumerate(cols):
        x = 0.04 + i * 0.315
        rounded(ax, x, 0.52, 0.27, 0.12, title, fc=fill, ec=color, fs=8.5, weight="bold", lw=1.2, radius=0.028)
        ax.text(x + 0.135, 0.47, sub, ha="center", va="top", fontsize=6.9, color=MUTED)
        for j, ex in enumerate(examples):
            rounded(ax, x + 0.012 + j * 0.086, 0.25, 0.078, 0.10, ex, fc="white", ec=color, fs=5.6, lw=0.75, radius=0.014)
        if i == 0:
            ax.plot([x + 0.08, x + 0.19], [0.12, 0.12], color=color, lw=1.9)
            ax.plot([x + 0.125, x + 0.145], [0.10, 0.14], color=color, lw=1.8)
            ax.plot([x + 0.145, x + 0.125], [0.10, 0.14], color=color, lw=1.8)
        elif i == 1:
            ax.plot([x + 0.08, x + 0.19], [0.12, 0.12], color=color, lw=1.3, linestyle=(0, (2, 2)))
        else:
            ax.plot([x + 0.08, x + 0.19], [0.12, 0.12], color=color, lw=5, alpha=0.55)

    save(fig, "constraint_policy_strip_candidate")


def main() -> None:
    clean_cascade()
    clean_atlas()
    clean_policy_strip()


if __name__ == "__main__":
    main()
