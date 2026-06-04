"""Build factual figures used by the submission draft.

The figures are intentionally generated from committed release reports and
deterministic sample output so the paper visuals stay tied to the artifact.
"""

from __future__ import annotations

import json
import math
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Circle

ROOT = Path(__file__).resolve().parents[2]
FIG_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from profilefoundry.linkage.orchestrator import build_household  # noqa: E402

plt.rcParams.update({
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "axes.edgecolor": "#CBD5E1",
    "axes.labelcolor": "#202938",
    "xtick.color": "#334155",
    "ytick.color": "#334155",
    "font.size": 10,
    "savefig.facecolor": "white",
})

COLORS = {
    "navy": "#17324D",
    "blue": "#2F6FBB",
    "teal": "#1F9E8A",
    "green": "#5FA85F",
    "gold": "#E3A72F",
    "red": "#C75146",
    "purple": "#7B61A8",
    "gray": "#EEF2F6",
    "pale_blue": "#E8F2FC",
    "pale_teal": "#E8F7F4",
    "pale_gold": "#FFF7E5",
    "pale_red": "#FCECEA",
    "line": "#6B7280",
    "ink": "#202938",
}


def _load_json(path: str) -> dict:
    return json.loads((ROOT / path).read_text())


def _clean_axes(ax) -> None:
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(False)


def _box(ax, xy, wh, text, *, fc="#FFFFFF", ec=None, lw=1.2, fs=10, weight="normal"):
    x, y = xy
    w, h = wh
    patch = FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle="round,pad=0.02,rounding_size=0.035",
        linewidth=lw,
        edgecolor=ec or COLORS["line"],
        facecolor=fc,
    )
    ax.add_patch(patch)
    ax.text(
        x + w / 2,
        y + h / 2,
        text,
        ha="center",
        va="center",
        fontsize=fs,
        color=COLORS["ink"],
        weight=weight,
        linespacing=1.15,
    )
    return patch


def _arrow(ax, start, end, *, color=None, rad=0.0, lw=1.5, shrinkA=0.0, shrinkB=0.0):
    ax.add_patch(
        FancyArrowPatch(
            start,
            end,
            arrowstyle="-|>",
            mutation_scale=12,
            linewidth=lw,
            color=color or COLORS["line"],
            connectionstyle=f"arc3,rad={rad}",
            shrinkA=shrinkA,
            shrinkB=shrinkB,
        )
    )


def save(fig, name: str) -> None:
    fig.tight_layout()
    fig.savefig(FIG_DIR / f"{name}.pdf", bbox_inches="tight")
    fig.savefig(FIG_DIR / f"{name}.png", bbox_inches="tight", dpi=220)
    plt.close(fig)


def render_dot(name: str, dot_source: str) -> None:
    """Render a Graphviz DOT diagram to a vector PDF and a preview PNG.

    Schematic (box-and-arrow) figures use a deterministic Graphviz layout engine
    instead of hand-placed matplotlib boxes, which avoids overlap and overflow.
    The .dot source is committed alongside the rendered artifacts.
    """
    dot_path = FIG_DIR / f"{name}.dot"
    dot_path.write_text(dot_source, encoding="utf-8")
    subprocess.run(["dot", "-Tpdf", str(dot_path), "-o", str(FIG_DIR / f"{name}.pdf")], check=True)
    subprocess.run(["dot", "-Tpng", "-Gdpi=200", str(dot_path), "-o", str(FIG_DIR / f"{name}.png")], check=True)


def _html_stack(title: str, color: str, items: list[str]) -> str:
    """A Graphviz HTML-like node label: a colored header over stacked item rows."""
    rows = "".join(f'<tr><td align="left">{it}</td></tr>' for it in items)
    return (
        f'<<table border="0" cellborder="1" cellspacing="0" cellpadding="9" '
        f'color="{color}" bgcolor="white">'
        f'<tr><td bgcolor="{color}"><font color="white"><b>{title}</b></font></td></tr>'
        f'{rows}</table>>'
    )


def architecture_overview() -> None:
    stages = [
        ("ref", "Reference grounding", COLORS["blue"], [
            "ACS / ONS / Census<br/>StatCan / ABS",
            "Name, geo, household<br/>and occupation pools",
            "Wikidata Bloom<br/>reserved email domains",
        ]),
        ("gen", "Deterministic generation", COLORS["teal"], [
            "Household-first<br/>composition sampler",
            "Person factory<br/>field dependency order",
            "Employer and family<br/>edge resolver",
            "Event backfill<br/>UUID5 event ids",
        ]),
        ("val", "Validation gates", COLORS["gold"], [
            "Pydantic schema<br/>and JSON Schema",
            "Semantic invariants<br/>+ replay checks",
            "KS distributional<br/>audit",
            "Leakage and collision<br/>audit",
        ]),
        ("rel", "Release views", COLORS["green"], [
            "Canonical JSONL",
            "10-table parquet<br/>star schema",
            "MANIFEST hashes<br/>+ datasheet",
        ]),
    ]
    nodes = "\n".join(f'  {nid} [label={_html_stack(t, c, items)}];' for nid, t, c, items in stages)
    label = (
        '<<b>End-to-end architecture of ProfileFoundry v1.0</b><br/><br/>'
        '<font point-size="11">Global seed + household / profile RNGs + reference manifest hash '
        '+ pinned generation date make validation reports auditable</font>>'
    )
    dot = f"""digraph architecture {{
  rankdir=LR;
  bgcolor="white";
  labelloc="t";
  label={label};
  fontname="Helvetica";
  node [shape=plaintext, fontname="Helvetica", fontsize=11];
  edge [color="{COLORS['line']}", penwidth=2.0, arrowsize=1.0];
{nodes}
  ref -> gen -> val -> rel;
}}
"""
    render_dot("architecture_overview", dot)


def release_composition() -> None:
    stats = _load_json("reports/v1_release/stats.json")
    validation = _load_json("reports/v1_release/validation.json")
    leakage = _load_json("reports/v1_release/leakage.json")

    fig = plt.figure(figsize=(13.5, 7.0))
    gs = fig.add_gridspec(2, 2, height_ratios=[1.1, 1.0], hspace=0.40, wspace=0.30)
    ax1 = fig.add_subplot(gs[0, 0])
    ax2 = fig.add_subplot(gs[0, 1])
    ax3 = fig.add_subplot(gs[1, 0])
    ax4 = fig.add_subplot(gs[1, 1])

    locales = list(stats["locales"].keys())
    vals = [stats["locales"][l] for l in locales]
    palette = [COLORS["blue"], COLORS["teal"], COLORS["purple"], COLORS["green"],
               COLORS["gold"], COLORS["red"], "#6C8EBF", "#91B66E"]
    ax1.bar(locales, vals, color=palette, edgecolor="white", linewidth=0.8)
    ax1.set_title("Locale mix (100K profiles)", weight="bold")
    ax1.set_ylabel("profiles")
    ax1.grid(axis="y", color="#D8DEE9", linewidth=0.8)
    for i, v in enumerate(vals):
        ax1.text(i, v + 900, f"{v/1000:.0f}K", ha="center", fontsize=8)

    row_counts = stats["row_counts"].copy()
    row_counts.pop("profiles.jsonl", None)
    labels = list(row_counts.keys())
    counts = [row_counts[l] for l in labels]
    ypos = range(len(labels))
    ax2.barh(list(ypos), counts, color=COLORS["teal"], edgecolor="white", linewidth=0.8)
    ax2.set_yticks(list(ypos))
    ax2.set_yticklabels([l.replace(".parquet", "") for l in labels], fontsize=8)
    ax2.set_xscale("log")
    ax2.set_title("Normalized release tables", weight="bold")
    ax2.set_xlabel("rows, log scale")
    ax2.grid(axis="x", color="#D8DEE9", linewidth=0.8)
    for y, v in zip(ypos, counts):
        ax2.text(v * 1.05, y, f"{v:,}", va="center", fontsize=8)

    attrs = ["age_ks_male", "age_ks_female", "education_ks", "marital_ks"]
    attr_names = ["age M", "age F", "edu", "marital"]
    x = range(len(validation))
    for j, attr in enumerate(attrs):
        ax3.plot(list(x), [validation[l][attr] for l in validation], marker="o", label=attr_names[j])
    ax3.axhline(0.10, color=COLORS["red"], linestyle="--", linewidth=1.2, label="per-attribute target")
    ax3.set_xticks(list(x))
    ax3.set_xticklabels(list(validation.keys()))
    max_gap = max(validation[l][attr] for l in validation for attr in attrs)
    ax3.set_ylim(0, max(0.15, max_gap * 1.15))
    ax3.set_title("Validation gaps by validated locale", weight="bold")
    ax3.set_ylabel("marginal gap")
    ax3.grid(axis="y", color="#D8DEE9", linewidth=0.8)
    ax3.legend(ncol=3, fontsize=7, frameon=False)

    self_details = "\n".join(leakage["self_collision"].get("details", []))
    name_dob_match = re.search(r"(\d+) \(given_name, family_name, dob\)", self_details)
    name_dob_collisions = int(name_dob_match.group(1)) if name_dob_match else 0
    raw_rates = [
        leakage["wikidata"]["n_leaks"] / leakage["wikidata"]["n_profiles"] * 100,
        leakage["email"]["n_leaks"] / max(1, leakage["email"]["metadata"].get("n_unique_emails", 1)) * 100,
        name_dob_collisions / leakage["self_collision"]["n_profiles"] * 100,
        0.0,
    ]
    rates = [max(rate, 0.001) for rate in raw_rates]
    audit_labels = ["Wikidata\nBloom", "Email syntax", "Name+dob\ncollision", "Personal email\ncollision"]
    ax4.bar(audit_labels, rates, color=[COLORS["green"], COLORS["gold"], COLORS["blue"], COLORS["purple"]], edgecolor="white", linewidth=0.8)
    ax4.axhline(0.5, color=COLORS["red"], linestyle="--", linewidth=1.2)
    ax4.text(-0.35, 0.62, "0.5% Wikidata\nthreshold", fontsize=7, color=COLORS["red"])
    ax4.set_yscale("log")
    ax4.set_title("Leakage and coincidence rates", weight="bold")
    ax4.set_ylabel("percent, log scale")
    ax4.grid(axis="y", color="#D8DEE9", linewidth=0.8)
    for i, (shown, raw) in enumerate(zip(rates, raw_rates)):
        label = "0%" if raw == 0 else f"{raw:.3g}%"
        ax4.text(i, shown * 1.18, label, ha="center", fontsize=8)

    fig.suptitle("Release composition and validation at a glance", fontsize=15, weight="bold", y=0.98)
    save(fig, "release_composition")


def validation_ks_audit() -> None:
    validation = _load_json("reports/v1_release/validation.json")
    locales = list(validation.keys())
    attrs = [
        ("age_ks_male", "age M", COLORS["blue"]),
        ("age_ks_female", "age F", COLORS["teal"]),
        ("education_ks", "education", COLORS["green"]),
        ("marital_ks", "marital", COLORS["purple"]),
    ]
    means = []
    for loc in locales:
        vals = [validation[loc][k] for k, _, _ in attrs]
        means.append(sum(vals) / len(vals))

    fig, ax = plt.subplots(figsize=(13.5, 5.2))
    x = list(range(len(locales)))
    width = 0.18
    for j, (key, label, color) in enumerate(attrs):
        offset = (j - 1.5) * width
        vals = [validation[loc][key] for loc in locales]
        ax.bar([i + offset for i in x], vals, width=width, label=label, color=color, edgecolor="white", linewidth=0.7)
        for i, v in enumerate(vals):
            ax.text(i + offset, v + 0.003, f"{v:.3f}", ha="center", va="bottom", fontsize=7, rotation=90)

    ax.plot(x, means, color=COLORS["red"], marker="o", linewidth=2.0, label="mean")
    for i, v in enumerate(means):
        ax.text(i, v + 0.006, f"mean {v:.3f}", ha="center", fontsize=8, color=COLORS["red"])

    ax.axhline(0.10, color=COLORS["red"], linestyle="--", linewidth=1.2)
    ax.text(len(locales) - 0.55, 0.103, "per-attribute target 0.10", fontsize=8, color=COLORS["red"], ha="right")
    ax.axhline(0.07, color=COLORS["line"], linestyle=":", linewidth=1.4)
    ax.text(len(locales) - 0.55, 0.073, "mean target 0.07", fontsize=8, color=COLORS["line"], ha="right")

    ax.set_xticks(x)
    ax.set_xticklabels(locales)
    ax.set_ylim(0, 0.128)
    ax.set_ylabel("marginal gap")
    ax.set_title("Distributional validation: disclosed gaps versus locked targets", fontsize=15, weight="bold", pad=12)
    ax.grid(axis="y", color="#D8DEE9", linewidth=0.8)
    ax.legend(ncol=5, frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.11))
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    save(fig, "validation_ks_audit")


def population_structure_main() -> None:
    """Main-paper distribution atlas built from the released parquet tables."""
    stats = _load_json("reports/v1_release/stats.json")
    profiles = pd.read_parquet(ROOT / "data/raw/profilefoundry-core-v1/profiles.parquet")
    households = pd.read_parquet(ROOT / "data/raw/profilefoundry-core-v1/households.parquet")

    locale_order = list(stats["locales"].keys())
    profiles = profiles[profiles["locale"].isin(locale_order)].copy()
    profiles["age"] = 2026 - profiles["dob"].astype(str).str.slice(0, 4).astype(int)
    age_bins = [17, 24, 34, 44, 54, 64, 80]
    age_labels = ["18-24", "25-34", "35-44", "45-54", "55-64", "65-80"]
    profiles["age_band"] = pd.cut(profiles["age"], bins=age_bins, labels=age_labels)

    fig = plt.figure(figsize=(13.8, 8.6))
    gs = fig.add_gridspec(2, 2, hspace=0.38, wspace=0.28)
    ax_age = fig.add_subplot(gs[0, 0])
    ax_hh = fig.add_subplot(gs[0, 1])
    ax_events = fig.add_subplot(gs[1, 0])
    ax_fin = fig.add_subplot(gs[1, 1])

    # (a) Age share heatmap.
    age_share = (
        pd.crosstab(profiles["locale"], profiles["age_band"], normalize="index")
        .reindex(index=locale_order, columns=age_labels)
        .fillna(0.0)
    )
    im = ax_age.imshow(age_share.values, cmap="YlGnBu", vmin=0.0, vmax=max(0.22, age_share.values.max()))
    ax_age.set_xticks(range(len(age_labels)))
    ax_age.set_xticklabels(age_labels, fontsize=8)
    ax_age.set_yticks(range(len(locale_order)))
    ax_age.set_yticklabels(locale_order, fontsize=9)
    ax_age.set_title("(a) Adult age mix by locale", loc="left", weight="bold")
    for i, loc in enumerate(locale_order):
        for j, _ in enumerate(age_labels):
            val = age_share.iloc[i, j]
            ax_age.text(j, i, f"{val * 100:.0f}", ha="center", va="center", fontsize=7,
                        color="white" if val > 0.14 else COLORS["ink"])
    cbar = fig.colorbar(im, ax=ax_age, fraction=0.046, pad=0.02)
    cbar.ax.set_ylabel("share of locale", fontsize=8)
    cbar.ax.tick_params(labelsize=7)

    # (b) Household composition as 100% stacked bars.
    hh_order = [
        "single",
        "couple_no_children",
        "couple_with_children",
        "single_parent_with_children",
        "cohabiting_no_children",
        "cohabiting_with_children",
        "multigenerational",
        "unrelated_adults",
    ]
    hh_labels = [
        "single",
        "couple",
        "couple + adult children",
        "single parent + adult children",
        "cohabiting",
        "cohabiting + adult children",
        "multigenerational",
        "unrelated adults",
    ]
    hh_colors = [
        COLORS["blue"],
        COLORS["teal"],
        COLORS["green"],
        COLORS["purple"],
        "#4BA3C7",
        "#D9822B",
        COLORS["gold"],
        COLORS["red"],
    ]
    hh_share = (
        pd.crosstab(households["locale"], households["composition_type_inferred"], normalize="index")
        .reindex(index=locale_order, columns=hh_order)
        .fillna(0.0)
    )
    left = [0.0] * len(locale_order)
    ypos = list(range(len(locale_order)))
    for cat, label, color in zip(hh_order, hh_labels, hh_colors):
        vals = hh_share[cat].tolist()
        ax_hh.barh(ypos, vals, left=left, color=color, edgecolor="white", linewidth=0.7, label=label)
        left = [a + b for a, b in zip(left, vals)]
    ax_hh.set_yticks(ypos)
    ax_hh.set_yticklabels(locale_order, fontsize=9)
    ax_hh.set_xlim(0, 1)
    ax_hh.set_xlabel("share of households")
    ax_hh.set_title("(b) Household composition", loc="left", weight="bold")
    ax_hh.grid(axis="x", color="#D8DEE9", linewidth=0.8)
    ax_hh.legend(ncol=2, fontsize=7, frameon=False, loc="lower center", bbox_to_anchor=(0.5, -0.24))

    # (c) Event counts grow with age; show robust quantiles, not individual dots.
    event_groups = [
        profiles.loc[profiles["age_band"] == band, "n_events"].dropna().to_numpy()
        for band in age_labels
    ]
    box = ax_events.boxplot(event_groups, patch_artist=True, showfliers=False, widths=0.58)
    for patch, color in zip(box["boxes"], [COLORS["blue"], COLORS["teal"], COLORS["green"], COLORS["gold"], COLORS["purple"], COLORS["red"]]):
        patch.set_facecolor(color)
        patch.set_alpha(0.78)
        patch.set_edgecolor("#FFFFFF")
    for part in ("whiskers", "caps", "medians"):
        for artist in box[part]:
            artist.set_color(COLORS["ink"])
            artist.set_linewidth(1.2)
    ax_events.set_xticklabels(age_labels, fontsize=8)
    ax_events.set_ylabel("events per profile")
    ax_events.set_title("(c) Timeline depth by age band", loc="left", weight="bold")
    ax_events.grid(axis="y", color="#D8DEE9", linewidth=0.8)

    # (d) Finance tiers, comparable categorical distribution across locales.
    finance_order = ["None", "Very Low", "Low", "Medium", "High", "Very High"]
    finance_labels = ["no file", "very low", "low", "medium", "high", "very high"]
    finance_colors = ["#CBD5E1", COLORS["blue"], COLORS["teal"], COLORS["green"], COLORS["gold"], COLORS["red"]]
    finance_share = (
        pd.crosstab(profiles["locale"], profiles["finance_status"].fillna("None"), normalize="index")
        .reindex(index=locale_order, columns=finance_order)
        .fillna(0.0)
    )
    left = [0.0] * len(locale_order)
    for cat, label, color in zip(finance_order, finance_labels, finance_colors):
        vals = finance_share[cat].tolist()
        ax_fin.barh(ypos, vals, left=left, color=color, edgecolor="white", linewidth=0.7, label=label)
        left = [a + b for a, b in zip(left, vals)]
    ax_fin.set_yticks(ypos)
    ax_fin.set_yticklabels(locale_order, fontsize=9)
    ax_fin.set_xlim(0, 1)
    ax_fin.set_xlabel("share of profiles")
    ax_fin.set_title("(d) Finance-file tier distribution", loc="left", weight="bold")
    ax_fin.grid(axis="x", color="#D8DEE9", linewidth=0.8)
    ax_fin.legend(ncol=3, fontsize=7, frameon=False, loc="lower center", bbox_to_anchor=(0.5, -0.30))

    for ax in (ax_age, ax_hh, ax_events, ax_fin):
        for spine in ("top", "right"):
            ax.spines[spine].set_visible(False)

    fig.suptitle("Distributional anatomy of ProfileFoundry-Core-100K", fontsize=16, weight="bold", y=0.985)
    save(fig, "population_structure_main")


def distributional_grounding_main() -> None:
    """Main-paper validation visual backed by release reports and source tables."""
    validation = _load_json("reports/v1_release/validation.json")
    profiles = pd.read_parquet(ROOT / "data/raw/profilefoundry-core-v1/profiles.parquet")
    profiles = profiles.copy()
    profiles["age"] = 2026 - profiles["dob"].astype(str).str.slice(0, 4).astype(int)

    locales = list(validation.keys())
    attrs = [
        ("age_ks_male", "age M", 0.10),
        ("age_ks_female", "age F", 0.10),
        ("education_ks", "educ.", 0.10),
        ("marital_ks", "marital", 0.10),
    ]
    values = []
    for loc in locales:
        row = [validation[loc][key] for key, _, _ in attrs]
        row.append(sum(row) / len(row))
        values.append(row)
    columns = [label for _, label, _ in attrs] + ["mean"]

    fig = plt.figure(figsize=(13.8, 6.6))
    gs = fig.add_gridspec(1, 2, width_ratios=[1.15, 1.0], wspace=0.28)
    ax_heat = fig.add_subplot(gs[0, 0])
    right = gs[0, 1].subgridspec(2, 1, hspace=0.35)
    ax_us = fig.add_subplot(right[0, 0])
    ax_in = fig.add_subplot(right[1, 0])

    im = ax_heat.imshow(values, cmap="YlOrRd", vmin=0.0, vmax=0.12)
    ax_heat.set_xticks(range(len(columns)))
    ax_heat.set_xticklabels(columns, fontsize=9)
    ax_heat.set_yticks(range(len(locales)))
    ax_heat.set_yticklabels(locales, fontsize=10)
    ax_heat.set_title("(a) Validation gaps versus locked targets", loc="left", weight="bold")
    for i, loc in enumerate(locales):
        for j, col in enumerate(columns):
            val = values[i][j]
            target = 0.07 if col == "mean" else 0.10
            color = "white" if val > 0.075 else COLORS["ink"]
            mark = "*" if val > target else ""
            ax_heat.text(j, i, f"{val:.3f}{mark}", ha="center", va="center", fontsize=9, color=color, weight="bold")
            if val > target:
                ax_heat.add_patch(plt.Rectangle((j - 0.5, i - 0.5), 1, 1, fill=False, edgecolor=COLORS["navy"], linewidth=1.8))
    cbar = fig.colorbar(im, ax=ax_heat, fraction=0.046, pad=0.03)
    cbar.ax.set_ylabel("marginal gap", fontsize=8)
    cbar.ax.tick_params(labelsize=7)
    ax_heat.text(0.0, -0.90, "* exceeds target: per-attribute 0.10, mean 0.07", fontsize=8, color=COLORS["line"], transform=ax_heat.transData)

    def plot_age_fit(ax, loc: str, title: str) -> None:
        ref = _load_json(f"data/reference/bootstrap/{loc.lower()}/age_sex.json")["data"]
        buckets = ref["age_buckets"]
        ref_mass = [m + f for m, f in zip(ref["male"], ref["female"])]
        kept = []
        ref_kept = []
        for b, w in zip(buckets, ref_mass):
            low = int(b[:-1]) if b.endswith("+") else int(b.split("-")[0])
            if low >= 80:
                continue
            kept.append(b)
            ref_kept.append(float(w))
        ref_total = sum(ref_kept) or 1.0
        ref_kept = [w / ref_total for w in ref_kept]

        def age_bucket(age: int) -> str | None:
            for b in kept:
                if b.endswith("+"):
                    if age >= int(b[:-1]):
                        return b
                else:
                    lo, hi = b.split("-")
                    if int(lo) <= age <= int(hi):
                        return b
            return None

        sub = profiles[profiles["locale"] == loc]
        obs_counts = sub["age"].map(age_bucket).value_counts()
        obs_total = obs_counts.sum() or 1.0
        obs = [obs_counts.get(b, 0) / obs_total for b in kept]
        x = list(range(len(kept)))
        ax.bar(x, ref_kept, color="#DDE5EE", edgecolor="white", linewidth=0.7, label="source table")
        ax.plot(x, obs, color=COLORS["blue"], marker="o", linewidth=2.0, markersize=4, label="release")
        for idx, b in enumerate(kept):
            if b in {"0-4", "5-9", "10-14"}:
                ax.axvspan(idx - 0.5, idx + 0.5, color=COLORS["pale_red"], alpha=0.65, zorder=0)
        ax.set_xticks(x)
        ax.set_xticklabels(kept, rotation=45, ha="right", fontsize=7)
        ax.set_ylim(0, max(max(ref_kept), max(obs)) * 1.25)
        ax.set_ylabel("share")
        ax.set_title(title, loc="left", weight="bold", fontsize=10)
        ax.grid(axis="y", color="#D8DEE9", linewidth=0.8)
        for spine in ("top", "right"):
            ax.spines[spine].set_visible(False)

    plot_age_fit(ax_us, "US", "(b) US age-bin fit")
    plot_age_fit(ax_in, "IN", "(c) IN age-bin fit")
    ax_us.legend(frameon=False, fontsize=8, loc="upper right")
    ax_in.text(0.03, -0.42, "pink bands are under-18 source bins; the release is adult-only by design",
               transform=ax_in.transAxes, fontsize=8, color=COLORS["line"])
    fig.suptitle("Distributional grounding: visible fit and disclosed misses", fontsize=16, weight="bold", y=0.98)
    save(fig, "distributional_grounding_main")


def star_schema() -> None:
    stats = _load_json("reports/v1_release/stats.json")
    rows = stats["row_counts"]

    satellites = [
        ("addresses", "addresses.parquet", rows["addresses.parquet"], "profile_id"),
        ("employment", "employment.parquet", rows["employment.parquet"], "profile_id, employer_id"),
        ("education", "education.parquet", rows["education.parquet"], "profile_id"),
        ("social_handles", "social_handles.parquet", rows["social_handles.parquet"], "profile_id, platform"),
        ("health_allergies", "health_allergies.parquet", rows["health_allergies.parquet"], "profile_id"),
        ("events", "events.parquet", rows["events.parquet"], "profile_id, event_id"),
        ("households", "households.parquet", rows["households.parquet"], "household_id"),
        ("relationships", "relationships.parquet", rows["relationships.parquet"], "profile_id_a/b"),
        ("employers", "employers.parquet", rows["employers.parquet"], "employer_id"),
    ]
    sat_nodes = "\n".join(
        f'  {nid} [label="{name}\\n{n:,} rows\\nFK: {key}"];'
        for nid, name, n, key in satellites
    )
    edges = "\n".join(f"  profiles -- {nid};" for nid, *_ in satellites)
    label = (
        '<<b>Parquet star schema exported by ProfileFoundry-Core-100K</b><br/><br/>'
        '<font point-size="11">All release files are hashed in MANIFEST.json; '
        'referential integrity is asserted at export time</font>>'
    )
    dot = f"""graph star_schema {{
  layout=twopi;
  root=profiles;
  ranksep=2.6;
  bgcolor="white";
  labelloc="t";
  label={label};
  fontname="Helvetica";
  node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=10,
        margin="0.16,0.10", fillcolor="{COLORS['pale_teal']}", color="{COLORS['teal']}"];
  edge [color="{COLORS['line']}", penwidth=1.4];
  profiles [label="profiles.parquet\\n{rows['profiles.parquet']:,} rows\\nPK: profile_id",
            fillcolor="white", color="{COLORS['navy']}", penwidth=2.2, fontsize=12];
{sat_nodes}
{edges}
}}
"""
    render_dot("star_schema", dot)


def leakage_flow() -> None:
    leakage = _load_json("reports/v1_release/leakage.json")
    self_collision = leakage["self_collision"]
    wikidata = leakage["wikidata"]
    email = leakage["email"]
    self_meta = self_collision.get("metadata", {})
    wikidata_meta = wikidata.get("metadata", {})
    email_meta = email.get("metadata", {})
    wikidata_rate = wikidata_meta.get("leakage_rate", 0.0) * 100
    email_mode = email.get("mode", email_meta.get("mode", "syntax_only"))
    email_total = email_meta.get("n_unique_emails", email.get("n_profiles", 0))
    self_details = "\n".join(self_collision.get("details", []))
    name_dob_count = int(re.search(r"(\d+) \(given_name, family_name, dob\)", self_details).group(1)) if re.search(r"(\d+) \(given_name, family_name, dob\)", self_details) else 0
    name_city_count = int(re.search(r"(\d+) \(given_name, family_name, birth_city\)", self_details).group(1)) if re.search(r"(\d+) \(given_name, family_name, birth_city\)", self_details) else 0
    audits = [
        ("self", COLORS["green"], "Self-collision audit",
         f"name+dob: {name_dob_count:,}\\nname+city: {name_city_count:,}\\npersonal email: 0",
         "self_i", "Expected duplicates\\nat population scale\\nreported, not filtered"),
        ("wiki", COLORS["blue"], "Wikidata Bloom scan",
         f"683,897 records\\n{wikidata['n_leaks']:,} flagged\\n{wikidata_rate:.3f}% < 0.5%",
         "wiki_i", "Below escalation\\nthreshold; dominated by\\ncommon-name coincidence"),
        ("mail", COLORS["gold"], "Email release audit",
         f"{email_total:,} emails\\n{email['n_leaks']} syntax findings\\nmode: {email_mode}",
         "mail_i", "Reserved domains;\\nsubstitute real domains\\nonly with filtering"),
    ]
    audit_nodes = "\n".join(
        f'  {aid} [label="{title}\\n{body}", color="{color}", fillcolor="white", penwidth=1.8];\n'
        f'  {iid} [label="{interp}", color="{color}", fillcolor="{COLORS["gray"]}"];'
        for aid, color, title, body, iid, interp in audits
    )
    flow = "\n".join(f"  src -> {aid} -> {iid};" for aid, _, _, _, iid, _ in audits)
    label = (
        '<<b>Leakage audit flow and interpretation</b><br/><br/>'
        f'<font point-size="11">Email mode: {email_mode}; Wikidata leak count {wikidata["n_leaks"]:,}</font>>'
    )
    dot = f"""digraph leakage {{
  rankdir=LR;
  bgcolor="white";
  labelloc="t";
  label={label};
  fontname="Helvetica";
  nodesep=0.45;
  ranksep=1.5;
  node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=10, margin="0.16,0.11"];
  edge [color="{COLORS['line']}", penwidth=1.6, arrowsize=0.9];
  src [label="100,000 synthetic\\nPerson Objects", fillcolor="white", color="{COLORS['navy']}", penwidth=2.2, fontsize=12];
{audit_nodes}
{flow}
}}
"""
    render_dot("leakage_audit_flow", dot)


def cli_surface() -> None:
    groups = [
        ("inspect", "Inspect", COLORS["blue"], [
            ("verify", "one profile per locale smoke test"),
            ("person", "single Person JSON"),
            ("household", "linked household JSON"),
        ]),
        ("generate", "Generate", COLORS["teal"], [
            ("scale", "n profile JSONL"),
            ("scale-households", "n households as Person JSONL"),
            ("export", "JSONL + 12 parquet files + card"),
        ]),
        ("audit", "Audit", COLORS["gold"], [
            ("validate", "KS, consistency, leakage snapshot"),
            ("scale-smoke", "throughput timing"),
        ]),
        ("release", "Release scripts", COLORS["green"], [
            ("run_full_core.py", "100K artifact + reports"),
            ("verify_reproducibility.py", "fixture byte check"),
            ("ingest_wikidata_persons.py", "Bloom leakage filter"),
            ("push_to_hf.py", "publish dataset bundle"),
        ]),
    ]

    def _cmd_table(title: str, color: str, items: list[tuple[str, str]]) -> str:
        rows = "".join(
            f'<tr><td align="left"><b>{cmd}</b>&nbsp;&mdash;&nbsp;{desc}</td></tr>'
            for cmd, desc in items
        )
        return (
            f'<<table border="0" cellborder="1" cellspacing="0" cellpadding="8" '
            f'color="{color}" bgcolor="white">'
            f'<tr><td bgcolor="{color}"><font color="white"><b>{title}</b></font></td></tr>'
            f'{rows}</table>>'
        )

    nodes = "\n".join(f"  {gid} [label={_cmd_table(t, c, items)}];" for gid, t, c, items in groups)
    order = " -> ".join(gid for gid, *_ in groups)
    dot = f"""digraph cli_surface {{
  rankdir=LR;
  bgcolor="white";
  labelloc="t";
  label=<<b>Command surface: from inspection to release</b>>;
  fontname="Helvetica";
  nodesep=0.5;
  node [shape=plaintext, fontname="Helvetica", fontsize=10];
  edge [style=invis];
{nodes}
  {order};
}}
"""
    render_dot("cli_surface", dot)


def example_profile_timeline() -> None:
    bundle = build_household(locale="CA", household_seq=1, global_seed=4321, today=date(2026, 5, 24))
    focal = max(bundle.persons, key=lambda p: len(p.events))
    spouse = next((p for p in bundle.persons if p.profile_id == focal.family.spouse), None)
    emp = focal.employment[-1] if focal.employment else None
    address = focal.addresses[-1] if focal.addresses else None

    fig, ax = plt.subplots(figsize=(13.5, 6.8))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    _clean_axes(ax)

    name = f"{focal.identity.given_name} {focal.identity.family_name}"
    card = [
        f"{name}",
        f"{focal.profile_id} | {focal.locale} | born {focal.identity.dob}",
        f"{focal.identity.marital_status}, {focal.identity.gender}",
        f"Address: {address.city}, {address.region}" if address else "Address: none",
        f"Job: {emp.job_title} at {emp.employer_name}" if emp else "Job: none",
        f"Finance: {focal.finance.finance_status or 'no file'} | credit {focal.finance.credit_score or 'null'}",
    ]
    _box(ax, (0.04, 0.58), (0.38, 0.30), "\n".join(card), fc="#FFFFFF", ec=COLORS["blue"], fs=10, weight="bold")

    ax.text(0.62, 0.89, "Household graph", ha="center", fontsize=12, weight="bold", color=COLORS["ink"])
    center = (0.62, 0.70)
    nodes = []
    n = len(bundle.persons)
    for i, p in enumerate(bundle.persons):
        angle = 2 * math.pi * i / max(n, 1)
        x = center[0] + 0.16 * math.cos(angle)
        y = center[1] + 0.12 * math.sin(angle)
        nodes.append((p, x, y))
    by_id = {p.profile_id: (x, y) for p, x, y in nodes}
    for p, x, y in nodes:
        for rel in [p.family.spouse] + p.family.children + p.family.parents + p.family.siblings:
            if rel and rel in by_id:
                x2, y2 = by_id[rel]
                ax.plot([x, x2], [y, y2], color="#AAB3BE", linewidth=1.0, zorder=0)
    for p, x, y in nodes:
        fc = COLORS["gold"] if p.profile_id == focal.profile_id else "#FFFFFF"
        ax.add_patch(Circle((x, y), 0.042, facecolor=fc, edgecolor=COLORS["navy"], linewidth=1.2))
        label = f"{p.identity.given_name}\n{p.profile_id.split('_')[-1]}"
        ax.text(x, y, label, ha="center", va="center", fontsize=7, color=COLORS["ink"])

    ax.text(0.50, 0.42, "Typed timeline", ha="center", fontsize=12, weight="bold", color=COLORS["ink"])
    events = sorted(focal.events, key=lambda e: e.date)
    shown = events[:7]
    x0, x1, y = 0.06, 0.94, 0.28
    ax.plot([x0, x1], [y, y], color=COLORS["line"], linewidth=2)
    for i, e in enumerate(shown):
        x = x0 + (x1 - x0) * i / max(len(shown) - 1, 1)
        color = [COLORS["blue"], COLORS["teal"], COLORS["gold"], COLORS["green"], COLORS["purple"], COLORS["red"], COLORS["navy"]][i % 7]
        ax.add_patch(Circle((x, y), 0.018, facecolor=color, edgecolor="white", linewidth=1.0, zorder=3))
        ax.text(x, y + 0.055, str(e.date), ha="center", fontsize=7)
        ax.text(x, y - 0.055, e.event_type.replace("_", " "), ha="center", fontsize=7)
    if len(events) > len(shown):
        ax.text(0.50, 0.12, f"{len(events) - len(shown)} later events omitted from visual; full JSON carries {len(events)} events.", ha="center", fontsize=9, color=COLORS["line"])

    ax.set_title("One deterministic Person Object as snapshot, linkage, and timeline", fontsize=15, weight="bold", pad=12)
    save(fig, "example_profile_timeline")


def main() -> None:
    architecture_overview()
    population_structure_main()
    distributional_grounding_main()
    release_composition()
    validation_ks_audit()
    star_schema()
    leakage_flow()
    cli_surface()
    example_profile_timeline()


if __name__ == "__main__":
    main()
