"""Generate the hero figure: one Person Object expanded into 4 panels.

Panels:
1. The Person JSON (truncated, monospace).
2. Household graph (boxes per member, spouse + child edges).
3. Employer with a few colleagues from shared employer_id.
4. Event timeline as a horizontal swimlane by event_type.

The figure deliberately uses one carefully chosen profile from the
v1.0 100K core release. Re-running this script regenerates
``hero.pdf`` from the current dataset.

Usage::

    python Paper/figures/make_hero.py
"""

from __future__ import annotations

import json
import sys
import textwrap
from collections import defaultdict
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.gridspec import GridSpec

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA = REPO_ROOT / "data" / "raw" / "profilefoundry-core-v1" / "profiles.jsonl"
OUT_PDF = REPO_ROOT / "Paper" / "figures" / "hero.pdf"
OUT_PNG = REPO_ROOT / "Paper" / "figures" / "hero.png"

# Hand-picked household + hero member for the figure. Documented for repro.
HERO_HOUSEHOLD_ID = "hh_us_0000105"   # 4-member couple_with_children
HERO_PROFILE_ID = "pf_us_0001050"     # Donna Bush, head, mother of household


def _load() -> tuple[dict, list[dict], list[dict]]:
    """Return (hero_profile, household_members, employer_colleagues)."""
    if not DATA.exists():
        print(f"Dataset not found at {DATA}. Run scripts/run_full_core.py first.", file=sys.stderr)
        sys.exit(1)

    members: list[dict] = []
    by_employer: defaultdict[str, list[dict]] = defaultdict(list)
    hero = None
    hero_emp_id = None
    # Two-pass: first walk to find hero + household; collect employer roster.
    with DATA.open() as f:
        for line in f:
            d = json.loads(line)
            if d["household_id"] == HERO_HOUSEHOLD_ID:
                members.append(d)
                if d["profile_id"] == HERO_PROFILE_ID:
                    hero = d
                    if d["employment"]:
                        hero_emp_id = d["employment"][0]["employer_id"]
            if d["employment"]:
                for e in d["employment"]:
                    by_employer[e["employer_id"]].append(d)
    if hero is None:
        raise RuntimeError(f"hero {HERO_PROFILE_ID} not found in dataset")
    members.sort(key=lambda p: p["identity"]["dob"])
    colleagues = []
    if hero_emp_id:
        colleagues = [p for p in by_employer[hero_emp_id] if p["profile_id"] != hero["profile_id"]]
        colleagues = colleagues[:4]
    return hero, members, colleagues


# ---------------------------------------------------------------------------
# Panels
# ---------------------------------------------------------------------------


def panel_json(ax, hero: dict) -> None:
    ax.set_axis_off()
    ax.set_title("(a) Person Object", loc="left", fontsize=12, weight="bold")

    # Build a truncated, pretty-printed JSON view.
    short = {
        "schema_version": hero["schema_version"],
        "profile_id": hero["profile_id"],
        "locale": hero["locale"],
        "identity": {
            "given_name": hero["identity"]["given_name"],
            "family_name": hero["identity"]["family_name"],
            "dob": hero["identity"]["dob"],
            "gender": hero["identity"]["gender"],
            "marital_status": hero["identity"]["marital_status"],
            "birth_city": hero["identity"].get("birth_city"),
        },
        "contact": {
            "personal_email": hero["contact"]["personal_email"],
            "phone_mobile": hero["contact"]["phone_mobile"],
        },
        "addresses": [{"city": hero["addresses"][0]["city"],
                       "region": hero["addresses"][0]["region"],
                       "postcode": hero["addresses"][0]["postcode"],
                       "valid_from": hero["addresses"][0]["valid_from"]}]
            if hero["addresses"] else [],
        "employment": [{"employer_name": hero["employment"][0]["employer_name"],
                        "job_title": hero["employment"][0]["job_title"],
                        "salary": hero["employment"][0]["salary"]}]
            if hero["employment"] else [],
        "finance": {
            "annual_income": hero["finance"]["annual_income"],
            "credit_score": hero["finance"]["credit_score"],
            "credit_score_scale": hero["finance"]["credit_score_scale"],
        },
        "household_id": hero["household_id"],
        "family": {
            "spouse": hero["family"]["spouse"],
            "children": hero["family"]["children"][:3],
        },
        "events": f"<{len(hero['events'])} events>",
    }
    text = json.dumps(short, indent=2)
    ax.text(0.02, 0.98, text, ha="left", va="top",
            family="monospace", fontsize=7, transform=ax.transAxes)


def panel_household(ax, hero: dict, members: list[dict]) -> None:
    ax.set_axis_off()
    ax.set_title("(b) Household graph", loc="left", fontsize=12, weight="bold")

    # Layout: spouse pair on top, children below.
    today_year = 2026
    by_id = {m["profile_id"]: m for m in members}
    adults = [m for m in members if (today_year - int(m["identity"]["dob"].split("-")[0])) >= 18
              and not (m["family"]["parents"] and any(p in by_id for p in m["family"]["parents"]))]
    children = [m for m in members if m not in adults]

    # Positions
    pos: dict[str, tuple[float, float]] = {}
    if len(adults) == 1:
        pos[adults[0]["profile_id"]] = (0.5, 0.75)
    else:
        for i, a in enumerate(adults):
            x = 0.3 + i * 0.4
            pos[a["profile_id"]] = (x, 0.75)
    for i, c in enumerate(children):
        x = (i + 1) / (len(children) + 1)
        pos[c["profile_id"]] = (x, 0.2)

    # Boxes
    for m in members:
        x, y = pos[m["profile_id"]]
        age = today_year - int(m["identity"]["dob"].split("-")[0])
        color = "#fde68a" if m["profile_id"] == hero["profile_id"] else "#e5e7eb"
        box = mpatches.FancyBboxPatch((x - 0.13, y - 0.07), 0.26, 0.14,
                                      boxstyle="round,pad=0.01", fc=color, ec="#374151", lw=1.2)
        ax.add_patch(box)
        nm = f"{m['identity']['given_name']} {m['identity']['family_name']}"
        ax.text(x, y + 0.025, nm, ha="center", va="center", fontsize=8, weight="bold")
        ax.text(x, y - 0.025, f"age {age} · {m['identity']['marital_status']}",
                ha="center", va="center", fontsize=7, color="#374151")

    # Edges
    # Spouse: line between the two adults if both marked spouse of each other
    if len(adults) >= 2:
        a, b = adults[0], adults[1]
        if a["family"].get("spouse") == b["profile_id"]:
            xa, ya = pos[a["profile_id"]]
            xb, yb = pos[b["profile_id"]]
            ax.plot([xa, xb], [ya, yb], "-", color="#b91c1c", lw=1.5, zorder=0)
            ax.text((xa + xb) / 2, ya + 0.04, "spouse", ha="center", fontsize=7, color="#b91c1c")
    # Parent-child: from midpoint of adults to each child
    if adults and children:
        if len(adults) == 1:
            xp, yp = pos[adults[0]["profile_id"]]
        else:
            xp = sum(pos[a["profile_id"]][0] for a in adults) / len(adults)
            yp = sum(pos[a["profile_id"]][1] for a in adults) / len(adults) - 0.07
        for c in children:
            xc, yc = pos[c["profile_id"]]
            ax.plot([xp, xc], [yp, yc + 0.07], "--", color="#0369a1", lw=1, zorder=0)

    ax.text(0.02, 0.03, f"household_id={hero['household_id']}",
            transform=ax.transAxes, fontsize=6.5, color="#6b7280")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)


def panel_employer(ax, hero: dict, colleagues: list[dict]) -> None:
    ax.set_axis_off()
    ax.set_title("(c) Employer + colleagues", loc="left", fontsize=12, weight="bold")
    if not hero["employment"]:
        ax.text(0.5, 0.5, "no employment record", ha="center", va="center")
        return

    emp = hero["employment"][0]
    cx, cy = 0.5, 0.78
    # Employer box (center, top)
    box = mpatches.FancyBboxPatch((cx - 0.30, cy - 0.07), 0.60, 0.14,
                                  boxstyle="round,pad=0.01", fc="#cffafe", ec="#0e7490", lw=1.5)
    ax.add_patch(box)
    ax.text(cx, cy + 0.025, emp["employer_name"], ha="center", va="center", fontsize=9, weight="bold")
    ax.text(cx, cy - 0.025, f"employer_id={emp['employer_id']}",
            ha="center", va="center", fontsize=7, color="#374151")

    people = [hero] + colleagues
    n = len(people)
    for i, p in enumerate(people):
        x = (i + 0.5) / n
        y = 0.30
        color = "#fde68a" if p["profile_id"] == hero["profile_id"] else "#f3f4f6"
        box = mpatches.FancyBboxPatch((x - 0.10, y - 0.07), 0.20, 0.14,
                                      boxstyle="round,pad=0.01", fc=color, ec="#374151", lw=1)
        ax.add_patch(box)
        nm = f"{p['identity']['given_name']} {p['identity']['family_name']}"
        title = p["employment"][0]["job_title"] if p["employment"] else "—"
        ax.text(x, y + 0.030, nm, ha="center", va="center", fontsize=7, weight="bold")
        ax.text(x, y - 0.020, title, ha="center", va="center", fontsize=6, color="#374151")
        # Edge employer → colleague
        ax.plot([cx, x], [cy - 0.07, y + 0.07], "-", color="#0e7490", lw=0.8, alpha=0.6, zorder=0)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)


def panel_timeline(ax, hero: dict) -> None:
    ax.set_title("(d) Event timeline", loc="left", fontsize=12, weight="bold")
    events = hero["events"]
    if not events:
        ax.text(0.5, 0.5, "no events", ha="center", va="center", transform=ax.transAxes)
        ax.set_axis_off()
        return

    palette = {
        "birth":        ("#bbf7d0", "#15803d"),
        "education":    ("#bae6fd", "#0369a1"),
        "move":         ("#fde68a", "#a16207"),
        "job_change":   ("#fbcfe8", "#9d174d"),
        "marriage":     ("#fecaca", "#b91c1c"),
        "divorce":      ("#e5e7eb", "#374151"),
        "name_change":  ("#ddd6fe", "#5b21b6"),
        "credit_event": ("#fed7aa", "#c2410c"),
    }
    types = list(palette.keys())
    by_type = defaultdict(list)
    for ev in events:
        by_type[ev["event_type"]].append(ev["date"])
    years = [int(ev["date"][:4]) for ev in events]
    y_min, y_max = min(years), max(years) + 1
    ax.set_xlim(y_min - 1, y_max + 1)
    ax.set_ylim(-0.5, len(types) - 0.5)
    ax.set_yticks(range(len(types)))
    ax.set_yticklabels(types, fontsize=8)
    ax.set_xlabel("year", fontsize=8)
    ax.tick_params(axis="x", labelsize=8)
    ax.grid(True, axis="x", alpha=0.2)
    for i, t in enumerate(types):
        fc, ec = palette[t]
        for d in by_type.get(t, []):
            y_year = int(d[:4]) + (int(d.split("-")[1]) - 1) / 12
            ax.scatter([y_year], [i], s=60, c=fc, edgecolor=ec, linewidth=1.2, zorder=3)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)


def main() -> int:
    hero, members, colleagues = _load()

    fig = plt.figure(figsize=(11.5, 8.5))
    gs = GridSpec(2, 2, figure=fig, hspace=0.30, wspace=0.10)

    ax_json = fig.add_subplot(gs[0, 0])
    ax_hh = fig.add_subplot(gs[0, 1])
    ax_emp = fig.add_subplot(gs[1, 0])
    ax_tl = fig.add_subplot(gs[1, 1])

    panel_json(ax_json, hero)
    panel_household(ax_hh, hero, members)
    panel_employer(ax_emp, hero, colleagues)
    panel_timeline(ax_tl, hero)

    fig.suptitle(
        "ProfileFoundry — One Person Object expanded",
        fontsize=14, weight="bold", y=0.99,
    )

    OUT_PDF.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT_PDF, bbox_inches="tight")
    fig.savefig(OUT_PNG, bbox_inches="tight", dpi=150)
    print(f"Wrote {OUT_PDF}")
    print(f"Wrote {OUT_PNG}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
