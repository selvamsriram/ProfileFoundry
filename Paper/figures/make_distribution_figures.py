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

PF_NAVY = "#3C3C46"
PF_BLUE = "#3D6FA3"
PF_GREEN = "#3F7D4F"
PF_TEAL = "#2F8079"
PF_GOLD = "#B07D2B"
PF_MAGENTA = "#A8487F"
PF_PURPLE = "#6B5AA6"
PF_RUST = "#A8503A"
PF_MUTED = "#5A6472"
PF_LIGHT_NEUTRAL = "#F6F6F4"
PF_LIGHT_BLUE = "#EDF2F8"
PF_LIGHT_GOLD = "#F8F1E6"
PF_LIGHT_GREEN = "#EEF4EF"
PF_LIGHT_MAGENTA = "#F6EEF3"
PF_LIGHT_PURPLE = "#F1EFF7"
PF_LIGHT_TEAL = "#EEF5F4"

def base_rc():
    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 8,
        "axes.titlesize": 9,
        "axes.labelsize": 8,
        "xtick.labelsize": 7,
        "ytick.labelsize": 7,
        "figure.dpi": 160,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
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
    colors = [PF_GOLD if m > 0.07 else PF_GREEN for m in means]
    bars = ax.bar(vlocs, means, color=colors, edgecolor=PF_NAVY, linewidth=0.6)
    ax.axhline(0.07, color=PF_RUST, linestyle="--", linewidth=1.0, label="mean target 0.07")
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
    colors = [PF_LIGHT_GOLD, PF_LIGHT_BLUE, PF_LIGHT_TEAL, PF_LIGHT_PURPLE]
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
    cmap = LinearSegmentedColormap.from_list("pf_gap", [PF_LIGHT_TEAL, PF_LIGHT_GOLD, PF_GOLD, PF_MAGENTA])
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
    ax.barh(y, vals_for_log, color=[PF_GREEN, PF_GOLD, PF_MAGENTA, PF_LIGHT_TEAL], edgecolor=PF_NAVY, linewidth=0.6)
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
    bars = ax.bar(comps, vals, color=[PF_LIGHT_BLUE, PF_LIGHT_GOLD, PF_MAGENTA], edgecolor=PF_NAVY, linewidth=0.6)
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
    bars = ax.bar(labels, vals, color=[PF_LIGHT_GREEN, PF_LIGHT_GOLD, PF_LIGHT_BLUE, PF_LIGHT_MAGENTA], edgecolor=PF_NAVY, linewidth=0.6)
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
    colors = [PF_BLUE, PF_PURPLE, PF_TEAL, PF_GOLD, PF_RUST]
    for j, attr in enumerate(attrs):
        vals = [validation[l][j] for l in locs]
        ax.bar(x + (j-2)*width, vals, width, label=attr, color=colors[j], edgecolor=PF_NAVY, linewidth=0.25)
    ax.axhline(0.10, color=PF_RUST, linestyle=":", linewidth=1.0)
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


def structural_distributions():
    base_rc()
    fig = plt.figure(figsize=(10.2, 6.2))
    gs = fig.add_gridspec(2, 3, hspace=0.58, wspace=0.38)

    # A. Release row composition by logical family.
    ax = fig.add_subplot(gs[0, 0])
    families = {
        "profile\nviews": row_counts["profiles.jsonl"] + row_counts["person_objects.parquet"] + row_counts["profiles.parquet"],
        "history\nrecords": row_counts["addresses.parquet"] + row_counts["employment.parquet"] + row_counts["education.parquet"] + row_counts["events.parquet"],
        "sparse\nsections": row_counts["social_handles.parquet"] + row_counts["health_allergies.parquet"],
        "entity\ndims": row_counts["households.parquet"] + row_counts["employers.parquet"],
        "graph\nedges": row_counts["relationships.parquet"],
    }
    labels = list(families.keys())
    vals = list(families.values())
    ax.bar(labels, vals, color=[PF_LIGHT_BLUE, PF_TEAL, PF_LIGHT_TEAL, PF_LIGHT_GOLD, PF_BLUE], edgecolor=PF_NAVY, linewidth=0.6)
    ax.set_yscale("log")
    ax.set_title("A. Row composition by view family", loc="left", color=PF_NAVY, fontweight="bold")
    ax.set_ylabel("Rows (log scale)")
    ax.grid(axis="y", which="both", alpha=0.22)
    for i, v in enumerate(vals):
        ax.text(i, v * 1.08, f"{v:,}", ha="center", va="bottom", fontsize=6, rotation=0)

    # B. Multiplicity distribution: rows per profile.
    ax = fig.add_subplot(gs[0, 1])
    keys = ["events", "relationships", "addresses", "social handles", "employment", "education", "allergies", "households", "employers"]
    per = [counts[k] / N_TOTAL for k in keys]
    y = np.arange(len(keys))
    ax.barh(y, per, color=PF_TEAL, edgecolor=PF_NAVY, linewidth=0.45)
    ax.set_yticks(y, keys)
    ax.invert_yaxis()
    ax.set_xlabel("Rows/entities per profile")
    ax.set_title("B. Structural density", loc="left", color=PF_NAVY, fontweight="bold")
    ax.grid(axis="x", alpha=0.25)
    for yi, v in zip(y, per):
        ax.text(v + 0.08, yi, f"{v:.2f}", va="center", fontsize=6)
    ax.set_xlim(0, max(per) + 1.2)

    # C. Validation gap spectrum.
    ax = fig.add_subplot(gs[0, 2])
    gap_items = []
    for loc, vals in validation.items():
        for attr, val in zip(["age M", "age F", "education", "marital"], vals[:4]):
            gap_items.append((f"{loc} {attr}", val))
    gap_items = sorted(gap_items, key=lambda kv: kv[1])
    labels = [k for k, _ in gap_items]
    vals = [v for _, v in gap_items]
    y = np.arange(len(vals))
    ax.barh(y, vals, color=[PF_GOLD if v > 0.10 else PF_BLUE for v in vals], edgecolor=PF_NAVY, linewidth=0.35)
    ax.axvline(0.10, color=PF_RUST, linestyle="--", linewidth=1.0)
    ax.set_yticks(y, labels)
    ax.tick_params(axis="y", labelsize=5.8)
    ax.set_xlabel("Gap")
    ax.set_title("C. Full-validation gap spectrum", loc="left", color=PF_NAVY, fontweight="bold")
    ax.grid(axis="x", alpha=0.25)

    # D. Locale validation coverage.
    ax = fig.add_subplot(gs[1, 0])
    full = sum(locales[k] for k in ["US", "UK", "IN", "CA", "AU"])
    light = N_TOTAL - full
    ax.bar(["full\nvalidation", "light\nvalidation"], [full, light], color=[PF_BLUE, PF_GOLD], edgecolor=PF_NAVY, linewidth=0.6)
    ax.set_ylabel("Profiles")
    ax.set_title("D. Validation coverage", loc="left", color=PF_NAVY, fontweight="bold")
    ax.grid(axis="y", alpha=0.25)
    for i, v in enumerate([full, light]):
        ax.text(i, v + 2500, f"{v:,}\n({v/N_TOTAL:.0%})", ha="center", fontsize=7)
    ax.set_ylim(0, 105000)

    # E. Leakage rates.
    ax = fig.add_subplot(gs[1, 1])
    leak_labels = ["name+DOB", "name+city", "Wikidata", "email"]
    leak_vals = [7 / N_TOTAL * 100, 1038 / N_TOTAL * 100, 342 / N_TOTAL * 100, 0.0001]
    true = [7 / N_TOTAL * 100, 1038 / N_TOTAL * 100, 342 / N_TOTAL * 100, 0]
    ax.bar(leak_labels, leak_vals, color=[PF_LIGHT_GREEN, PF_LIGHT_GOLD, PF_MAGENTA, PF_LIGHT_MAGENTA], edgecolor=PF_NAVY, linewidth=0.6)
    ax.set_yscale("log")
    ax.set_ylabel("Percent (log scale)")
    ax.set_title("E. Collision/leakage rates", loc="left", color=PF_NAVY, fontweight="bold")
    ax.grid(axis="y", which="both", alpha=0.22)
    ax.tick_params(axis="x", rotation=18)
    for i, (v, tv) in enumerate(zip(leak_vals, true)):
        ax.text(i, v * 1.25, "0" if tv == 0 else f"{tv:.3f}%", ha="center", fontsize=7)

    # F. Release artifacts.
    ax = fig.add_subplot(gs[1, 2])
    art_labels = ["JSONL", "profile\nviews", "normalized\ntables", "reports +\nmanifest"]
    art_vals = [1, 2, 10, 5]
    ax.bar(art_labels, art_vals, color=[PF_GOLD, PF_LIGHT_BLUE, PF_TEAL, PF_LIGHT_GOLD], edgecolor=PF_NAVY, linewidth=0.6)
    ax.set_ylabel("Artifact count")
    ax.set_title("F. Release package composition", loc="left", color=PF_NAVY, fontweight="bold")
    ax.grid(axis="y", alpha=0.25)
    for i, v in enumerate(art_vals):
        ax.text(i, v + 0.25, str(v), ha="center", fontsize=8)
    ax.set_ylim(0, 12)

    fig.suptitle("Appendix structural distributions from the release reports", x=0.01, ha="left", fontsize=12, fontweight="bold", color=PF_NAVY)
    save(fig, "structural_distributions.pdf")


# Extend the command-line entry point without removing the earlier figure calls.
if __name__ == "__main__":
    try:
        structural_distributions()
    except NameError:
        pass
