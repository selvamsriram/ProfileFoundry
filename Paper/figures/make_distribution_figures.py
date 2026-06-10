#!/usr/bin/env python3
"""Deterministic vector figures for the ProfileFoundry paper.

All values are copied from the v1_release stats, validation, and leakage reports.
The script uses only aggregate release evidence and emits PDF figures.
"""
from __future__ import annotations

from pathlib import Path
import math
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

OUT = Path(__file__).resolve().parent

# Aggregate release evidence.
N_TOTAL = 100_000
locales = {"US": 35_000, "UK": 20_000, "IN": 20_000, "CA": 8_000, "AU": 7_000, "IE": 4_000, "NZ": 3_000, "PH": 3_000}
counts = {
    "events": 709_228,
    "addresses": 167_089,
    "employment": 111_955,
    "education": 74_738,
    "social handles": 135_103,
    "allergies": 36_792,
    "households": 40_338,
    "employers": 52_491,
    "relationships": 518_564,
}
validation = {
    "US": [0.104, 0.100, 0.004, 0.091, 0.075],
    "UK": [0.101, 0.093, 0.011, 0.095, 0.075],
    "IN": [0.124, 0.124, 0.002, 0.104, 0.089],
    "CA": [0.109, 0.102, 0.007, 0.080, 0.074],
    "AU": [0.116, 0.102, 0.010, 0.083, 0.078],
}
leakage_rates = {
    "name+DOB\nself-collision": 7 / N_TOTAL,
    "name+city\nself-collision": 1038 / N_TOTAL,
    "Wikidata\nBloom hits": 342 / N_TOTAL,
    "email\nfindings": 0.0,
}
row_counts = {
    "profiles.jsonl": 100_000,
    "person_objects.parquet": 100_000,
    "profiles.parquet": 100_000,
    "addresses.parquet": 167_089,
    "employment.parquet": 111_955,
    "education.parquet": 74_738,
    "social_handles.parquet": 135_103,
    "health_allergies.parquet": 36_792,
    "events.parquet": 709_228,
    "households.parquet": 40_338,
    "employers.parquet": 52_491,
    "relationships.parquet": 518_564,
}

PF_NAVY = "#17324D"
PF_BLUE = "#2F70B7"
PF_TEAL = "#1F9E8A"
PF_GOLD = "#A76B00"
PF_MUTED = "#5A6470"
PF_LIGHT_BLUE = "#F4F8FB"
PF_LIGHT_GOLD = "#FFF8E8"
PF_LIGHT_TEAL = "#F0FAF8"

def base_rc():
    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 8,
        "axes.titlesize": 9,
        "axes.labelsize": 8,
        "xtick.labelsize": 7,
        "ytick.labelsize": 7,
        "figure.dpi": 160,
        "savefig.bbox": "tight",
        "savefig.pad_inches": 0.02,
        "axes.spines.top": False,
        "axes.spines.right": False,
    })

def save(fig, name: str):
    fig.savefig(OUT / name, format="pdf", metadata={"Creator": "ProfileFoundry deterministic figure script"})
    plt.close(fig)

def release_dashboard():
    base_rc()
    fig = plt.figure(figsize=(10.2, 5.3))
    gs = fig.add_gridspec(2, 2, hspace=0.48, wspace=0.26)

    # A: locale mix.
    ax = fig.add_subplot(gs[0, 0])
    locs = list(locales.keys())
    vals = [locales[k] / 1000 for k in locs]
    bars = ax.bar(locs, vals, color=[PF_BLUE if k in {"US", "UK", "IN", "CA", "AU"} else PF_GOLD for k in locs], edgecolor=PF_NAVY, linewidth=0.6)
    ax.set_title("A. Locale mix (100K profiles)", loc="left", color=PF_NAVY, fontweight="bold")
    ax.set_ylabel("Profiles (thousands)")
    ax.set_ylim(0, 40)
    ax.grid(axis="y", alpha=0.25)
    for b, k in zip(bars, locs):
        ax.text(b.get_x()+b.get_width()/2, b.get_height()+0.8, f"{locales[k]//1000}K", ha="center", va="bottom", fontsize=7)
    ax.text(0.02, 0.94, "Full validation: US, UK, IN, CA, AU\nLight validation: IE, NZ, PH", transform=ax.transAxes, va="top", fontsize=7, color=PF_MUTED, bbox=dict(facecolor="white", alpha=0.8, edgecolor="none", pad=2))

    # B: rows per profile.
    ax = fig.add_subplot(gs[0, 1])
    keys = ["events", "relationships", "addresses", "social handles", "employment", "education", "allergies"]
    per = [counts[k] / N_TOTAL for k in keys]
    y = np.arange(len(keys))
    ax.barh(y, per, color=PF_TEAL, edgecolor=PF_NAVY, linewidth=0.5)
    ax.set_yticks(y, keys)
    ax.invert_yaxis()
    ax.set_xlabel("Rows per profile")
    ax.set_title("B. Multiplicity beyond flat rows", loc="left", color=PF_NAVY, fontweight="bold")
    ax.grid(axis="x", alpha=0.25)
    for yi, v in zip(y, per):
        ax.text(v + 0.05, yi, f"{v:.2f}x", va="center", fontsize=7)
    ax.set_xlim(0, max(per) + 1.0)

    # C: validation means.
    ax = fig.add_subplot(gs[1, 0])
    vlocs = list(validation.keys())
    means = [validation[k][4] for k in vlocs]
    colors = [PF_GOLD if m > 0.07 else PF_TEAL for m in means]
    bars = ax.bar(vlocs, means, color=colors, edgecolor=PF_NAVY, linewidth=0.6)
    ax.axhline(0.07, color="#9B1C31", linestyle="--", linewidth=1.0, label="mean target 0.07")
    ax.set_ylim(0, 0.105)
    ax.set_ylabel("Mean marginal gap")
    ax.set_title("C. Validation means are disclosed, not tuned away", loc="left", color=PF_NAVY, fontweight="bold")
    ax.grid(axis="y", alpha=0.25)
    for b, m in zip(bars, means):
        ax.text(b.get_x()+b.get_width()/2, b.get_height()+0.004, f"{m:.3f}", ha="center", va="bottom", fontsize=7)
    ax.legend(frameon=False, fontsize=7, loc="upper right")

    # D: release graph entities.
    ax = fig.add_subplot(gs[1, 1])
    entity_keys = ["households", "employers", "relationships", "events"]
    vals = [counts[k] for k in entity_keys]
    colors = [PF_LIGHT_GOLD, PF_LIGHT_BLUE, PF_LIGHT_TEAL, "#EAF3FA"]
    bars = ax.bar(entity_keys, vals, color=colors, edgecolor=PF_NAVY, linewidth=0.7)
    ax.set_yscale("log")
    ax.set_ylabel("Rows / entities (log scale)")
    ax.set_title("D. Linked and temporal structure", loc="left", color=PF_NAVY, fontweight="bold")
    ax.grid(axis="y", which="both", alpha=0.22)
    ax.tick_params(axis="x", rotation=14)
    for b, v in zip(bars, vals):
        ax.text(b.get_x()+b.get_width()/2, v*1.06, f"{v:,}", ha="center", va="bottom", fontsize=7)

    fig.suptitle("ProfileFoundry-Core-100K release distributions", x=0.01, ha="left", fontsize=12, fontweight="bold", color=PF_NAVY)
    save(fig, "release_dashboard.pdf")


def validation_heatmap():
    base_rc()
    attrs = ["age M", "age F", "education", "marital"]
    locs = list(validation.keys())
    data = np.array([validation[l][:4] for l in locs])
    cmap = LinearSegmentedColormap.from_list("pf_gap", ["#F0FAF8", "#FFF8E8", "#F4C27A", "#B04A5A"])
    fig, ax = plt.subplots(figsize=(6.5, 2.6))
    im = ax.imshow(data, cmap=cmap, vmin=0, vmax=0.13, aspect="auto")
    ax.set_xticks(range(len(attrs)), attrs)
    ax.set_yticks(range(len(locs)), locs)
    ax.set_title("Maximum bucket-share gaps by full-validation locale", loc="left", color=PF_NAVY, fontweight="bold")
    for i in range(data.shape[0]):
        for j in range(data.shape[1]):
            val = data[i, j]
            txt_color = "white" if val >= 0.105 else PF_NAVY
            mark = "*" if val > 0.10 else ""
            ax.text(j, i, f"{val:.3f}{mark}", ha="center", va="center", color=txt_color, fontsize=8, fontweight="bold" if val > 0.10 else "normal")
    cbar = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.03)
    cbar.set_label("gap")
    ax.text(0.0, -0.23, "* exceeds the locked per-attribute target of 0.10. Mean target is 0.07; all five means are above it.", transform=ax.transAxes, fontsize=7, color=PF_MUTED)
    save(fig, "validation_heatmap.pdf")


def leakage_dashboard():
    base_rc()
    fig = plt.figure(figsize=(10.2, 3.8))
    gs = fig.add_gridspec(1, 3, wspace=0.35)

    # Rates.
    ax = fig.add_subplot(gs[0, 0])
    keys = list(leakage_rates.keys())
    vals = [leakage_rates[k] * 100 for k in keys]
    vals_for_log = [v if v > 0 else 0.0001 for v in vals]
    y = np.arange(len(keys))
    ax.barh(y, vals_for_log, color=[PF_TEAL, PF_GOLD, PF_BLUE, PF_LIGHT_TEAL], edgecolor=PF_NAVY, linewidth=0.6)
    ax.set_yticks(y, keys)
    ax.invert_yaxis()
    ax.set_xscale("log")
    ax.set_xlabel("Percent of profiles (log scale)")
    ax.set_title("A. Collision and leakage rates", loc="left", color=PF_NAVY, fontweight="bold")
    ax.grid(axis="x", which="both", alpha=0.25)
    for yi, true_v, plot_v in zip(y, vals, vals_for_log):
        label = "0" if true_v == 0 else f"{true_v:.3f}%"
        ax.text(plot_v * 1.3, yi, label, va="center", fontsize=7)

    # Wikidata hit components.
    ax = fig.add_subplot(gs[0, 1])
    comps = ["year key", "city key", "profiles flagged"]
    vals = [231, 118, 342]
    bars = ax.bar(comps, vals, color=[PF_LIGHT_BLUE, PF_LIGHT_GOLD, PF_BLUE], edgecolor=PF_NAVY, linewidth=0.6)
    ax.set_ylabel("Bloom hits")
    ax.set_title("B. Wikidata Bloom hit components", loc="left", color=PF_NAVY, fontweight="bold")
    ax.grid(axis="y", alpha=0.25)
    ax.tick_params(axis="x", rotation=20)
    for b, v in zip(bars, vals):
        ax.text(b.get_x()+b.get_width()/2, v+8, f"{v}", ha="center", fontsize=8)
    ax.text(0.05, 0.92, "Year/city categories are non-exclusive", transform=ax.transAxes, fontsize=7, color=PF_MUTED, va="top")

    # Uniqueness / syntax.
    ax = fig.add_subplot(gs[0, 2])
    labels = ["unique\nname+DOB", "unique\nname+city", "unique\npersonal emails", "bad email\nsyntax"]
    vals = [99_993 / 100_000 * 100, 98_906 / 100_000 * 100, 100_000 / 100_000 * 100, 0]
    bars = ax.bar(labels, vals, color=[PF_LIGHT_TEAL, PF_LIGHT_GOLD, PF_LIGHT_BLUE, "#F7D7DD"], edgecolor=PF_NAVY, linewidth=0.6)
    ax.set_ylim(0, 105)
    ax.set_ylabel("Percent")
    ax.set_title("C. Exact uniqueness checks", loc="left", color=PF_NAVY, fontweight="bold")
    ax.grid(axis="y", alpha=0.25)
    ax.tick_params(axis="x", rotation=18)
    for b, v in zip(bars, vals):
        ax.text(b.get_x()+b.get_width()/2, v+1.4, f"{v:.2f}%" if v else "0", ha="center", fontsize=7)

    fig.suptitle("Release leakage evidence", x=0.01, ha="left", fontsize=12, fontweight="bold", color=PF_NAVY)
    save(fig, "leakage_dashboard.pdf")


def release_inventory():
    base_rc()
    items = sorted(row_counts.items(), key=lambda kv: kv[1])
    labels = [k.replace(".parquet", "").replace(".jsonl", "") for k, _ in items]
    vals = [v for _, v in items]
    fig, ax = plt.subplots(figsize=(7.0, 4.8))
    y = np.arange(len(labels))
    ax.barh(y, vals, color=PF_BLUE, edgecolor=PF_NAVY, linewidth=0.5)
    ax.set_yticks(y, labels)
    ax.set_xscale("log")
    ax.set_xlabel("Rows (log scale)")
    ax.set_title("Row counts for row-counted release views", loc="left", color=PF_NAVY, fontweight="bold")
    ax.grid(axis="x", which="both", alpha=0.25)
    for yi, v in zip(y, vals):
        ax.text(v * 1.04, yi, f"{v:,}", va="center", fontsize=7)
    save(fig, "release_inventory_bars.pdf")


def validation_target_bars():
    base_rc()
    locs = list(validation.keys())
    attrs = ["age M", "age F", "education", "marital", "mean"]
    fig, ax = plt.subplots(figsize=(7.0, 3.6))
    x = np.arange(len(locs))
    width = 0.15
    colors = [PF_BLUE, "#699BC9", PF_TEAL, PF_GOLD, "#9B1C31"]
    for j, attr in enumerate(attrs):
        vals = [validation[l][j] for l in locs]
        ax.bar(x + (j-2)*width, vals, width, label=attr, color=colors[j], edgecolor=PF_NAVY, linewidth=0.25)
    ax.axhline(0.10, color="#9B1C31", linestyle=":", linewidth=1.0)
    ax.axhline(0.07, color=PF_MUTED, linestyle="--", linewidth=1.0)
    ax.set_xticks(x, locs)
    ax.set_ylabel("Gap")
    ax.set_ylim(0, 0.14)
    ax.set_title("Validation target audit", loc="left", color=PF_NAVY, fontweight="bold")
    ax.grid(axis="y", alpha=0.25)
    ax.legend(ncol=3, frameon=False, fontsize=7)
    ax.text(0.02, 0.96, "Dotted = per-attribute target 0.10; dashed = mean target 0.07", transform=ax.transAxes, va="top", fontsize=7, color=PF_MUTED)
    save(fig, "validation_target_bars.pdf")

if __name__ == "__main__":
    release_dashboard()
    validation_heatmap()
    leakage_dashboard()
    release_inventory()
    validation_target_bars()
