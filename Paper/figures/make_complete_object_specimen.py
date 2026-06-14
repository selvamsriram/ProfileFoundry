from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib import patches


OUT = Path(__file__).with_name("complete_object_specimen.pdf")

NAVY = "#3C3C46"
BLUE = "#3D6FA3"
LIGHT_BLUE = "#EDF2F8"
PANEL_BLUE = "#F6F6F4"
TEAL = "#2F8079"
LIGHT_TEAL = "#EEF5F4"
GOLD = "#B07D2B"
LIGHT_GOLD = "#F8F1E6"
ROSE = "#A8487F"
LIGHT_ROSE = "#F6EEF3"
MUTED = "#5A6472"
DARK = "#1F2933"


def box(ax, x, y, w, h, fc, ec=NAVY, lw=1.1, radius=0.08, z=1):
    p = patches.FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle=f"round,pad=0.012,rounding_size={radius}",
        linewidth=lw,
        edgecolor=ec,
        facecolor=fc,
        zorder=z,
    )
    ax.add_patch(p)
    return p


def label(ax, x, y, text, size=8, weight="normal", color=DARK, ha="left", va="top", z=5):
    ax.text(x, y, text, fontsize=size, fontweight=weight, color=color, ha=ha, va=va, zorder=z)


def chip(ax, x, y, text, fc=PANEL_BLUE, ec=NAVY, color=DARK, size=7.2, w=None):
    if w is None:
        w = max(0.42, 0.055 * len(text) + 0.18)
    h = 0.28
    box(ax, x, y - h, w, h, fc, ec, lw=0.8, radius=0.055, z=3)
    label(ax, x + w / 2, y - h / 2, text, size=size, weight="bold", color=color, ha="center", va="center", z=6)
    return w


def arrow(ax, xy1, xy2, color=MUTED, lw=1.0, style="-|>", connection="arc3,rad=0.0", z=2):
    ax.annotate(
        "",
        xy=xy2,
        xytext=xy1,
        arrowprops=dict(arrowstyle=style, color=color, lw=lw, shrinkA=2, shrinkB=2, connectionstyle=connection),
        zorder=z,
    )


def person_node(ax, x, y, name, sub, fc=LIGHT_TEAL, ec=TEAL, w=1.12, h=0.48, size=7.2):
    box(ax, x - w / 2, y - h / 2, w, h, fc, ec, lw=1.0, radius=0.08, z=4)
    label(ax, x, y + 0.09, name, size=size, weight="bold", ha="center", va="center", z=7)
    label(ax, x, y - 0.12, sub, size=size - 0.6, ha="center", va="center", z=7)


def draw():
    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
    })
    fig, ax = plt.subplots(figsize=(15.6, 7.0))
    ax.set_xlim(0, 15.6)
    ax.set_ylim(0, 7.0)
    ax.axis("off")

    # Header
    box(ax, 0.22, 6.23, 15.16, 0.55, NAVY, NAVY, lw=1.0, radius=0.11)
    label(ax, 0.45, 6.58, "Complete US Person Object Specimen", size=15, weight="bold", color="white", va="center")
    label(ax, 7.95, 6.58, "Joe Bright  |  pf_us_0020980  |  household hh_us_0002098  |  seed 4321", size=9.8, color="white", va="center")
    label(ax, 0.45, 6.34, "Selected from the deterministic generator; identifiers and email local-parts are abbreviated for the figure.", size=7.4, color="#D9DFEA", va="center")

    # Snapshot column
    box(ax, 0.25, 3.62, 3.45, 2.42, LIGHT_BLUE, NAVY, radius=0.10)
    label(ax, 0.47, 5.83, "1  Current Snapshot", size=10.5, weight="bold", color=NAVY)
    label(ax, 0.49, 5.49, "Identity", size=8.4, weight="bold")
    chip(ax, 1.36, 5.54, "age 50", w=0.64)
    chip(ax, 2.08, 5.54, "married", w=0.82)
    chip(ax, 3.00, 5.54, "US", w=0.46)
    label(ax, 0.49, 5.05, "Address", size=8.4, weight="bold")
    chip(ax, 1.42, 5.10, "Providence, RI", fc="white", w=1.48)
    label(ax, 0.49, 4.62, "Work", size=8.4, weight="bold")
    chip(ax, 1.12, 4.67, "Paralegal", fc="white", w=0.98)
    chip(ax, 2.18, 4.67, "Hart-Turner", fc="white", w=0.96)
    label(ax, 0.49, 4.18, "Signals", size=8.4, weight="bold")
    chip(ax, 1.38, 4.23, "FICO 688", fc=LIGHT_ROSE, ec=ROSE, w=0.95)
    chip(ax, 2.38, 4.23, "Medium", fc=LIGHT_ROSE, ec=ROSE, w=0.72)
    chip(ax, 0.49, 3.82, "chronic illness flag", fc="white", w=1.65)
    chip(ax, 2.28, 3.82, "O+", fc="white", w=0.42)

    # Contact / IDs
    box(ax, 0.25, 1.22, 3.45, 2.08, LIGHT_GOLD, GOLD, radius=0.10)
    label(ax, 0.47, 3.10, "2  Contact + Identifier Surface", size=10.2, weight="bold", color=GOLD)
    chip(ax, 0.49, 2.76, "personal email reserved", fc="white", ec=GOLD, w=1.92)
    chip(ax, 0.49, 2.37, "work email reserved", fc="white", ec=GOLD, w=1.76)
    chip(ax, 0.49, 1.98, "passport present", fc="white", ec=GOLD, w=1.38)
    chip(ax, 1.98, 1.98, "SSN-like ID", fc="white", ec=GOLD, w=1.08)
    chip(ax, 0.49, 1.59, "license null", fc="white", ec=GOLD, w=1.08)
    chip(ax, 1.70, 1.59, "emergency -> spouse", fc="white", ec=GOLD, w=1.62, size=6.1)

    # Household graph
    box(ax, 4.02, 3.62, 5.04, 2.42, LIGHT_TEAL, TEAL, radius=0.10)
    label(ax, 4.23, 5.83, "3  Household Linkage Graph", size=10.5, weight="bold", color=TEAL)
    label(ax, 4.25, 5.55, "six co-resident adults; spouse and parent-child endpoints resolve", size=7.4, color=MUTED)
    person_node(ax, 6.50, 4.82, "Joe", "50 | head", fc=LIGHT_BLUE, ec=NAVY, w=1.05, h=0.52, size=8.0)
    person_node(ax, 7.95, 4.82, "Kathleen", "57 | spouse", w=1.22, h=0.52)
    person_node(ax, 4.78, 3.98, "Thomas", "27", w=0.95, h=0.46)
    person_node(ax, 5.90, 3.98, "Jill", "24", w=0.82, h=0.46)
    person_node(ax, 7.02, 3.98, "John", "21", w=0.82, h=0.46)
    person_node(ax, 8.14, 3.98, "Heather", "18", w=0.98, h=0.46)
    arrow(ax, (7.02, 4.82), (7.43, 4.82), color=TEAL, lw=1.5, style="<->")
    label(ax, 7.22, 5.03, "spouse", size=6.5, color=TEAL, ha="center", va="bottom")
    for x in [4.78, 5.90, 7.02, 8.14]:
        arrow(ax, (6.50, 4.55), (x, 4.22), color=BLUE, lw=0.9, style="-|>")
        arrow(ax, (7.95, 4.55), (x, 4.22), color=BLUE, lw=0.9, style="-|>")

    # Replay badges
    box(ax, 9.35, 3.62, 6.00, 2.42, LIGHT_ROSE, ROSE, radius=0.10)
    label(ax, 9.57, 5.83, "4  Constructive Consistency Checks", size=10.5, weight="bold", color=ROSE)
    badges = [
        ("latest move", "Providence, RI"),
        ("latest job", "Paralegal @ Hart-Turner"),
        ("spouse edge", "mutual"),
        ("adult children", "both parents resolve"),
        ("email domains", "reserved namespace"),
        ("provenance", "seed + manifest hash"),
    ]
    x0, y0 = 9.58, 5.43
    for i, (a, b) in enumerate(badges):
        col = i % 2
        row = i // 2
        x = x0 + col * 2.85
        y = y0 - row * 0.58
        box(ax, x, y - 0.42, 2.58, 0.44, "white", ROSE, lw=0.75, radius=0.055, z=3)
        label(ax, x + 0.12, y - 0.08, a, size=6.9, weight="bold", color=ROSE, va="center")
        label(ax, x + 0.12, y - 0.28, b, size=6.5, color=DARK, va="center")

    # Timeline panel
    box(ax, 4.02, 0.62, 7.35, 2.60, "white", "#3D6FA3", radius=0.10)
    label(ax, 4.23, 3.01, "5  Event Trace Projected Into Histories", size=10.5, weight="bold", color="#3D6FA3")
    label(ax, 4.25, 2.74, "15 typed events: birth, education, marriage, moves, job changes, and credit events", size=7.2, color=MUTED)
    # Axis
    x_start, x_end = 5.16, 10.78
    y_addr, y_job, y_evt = 2.20, 1.48, 0.88
    for y, txt, col in [(y_addr, "address", GOLD), (y_job, "employment", "#3D6FA3"), (y_evt, "events", ROSE)]:
        label(ax, 4.24, y + 0.03, txt, size=7.2, weight="bold", color=col, ha="left", va="center")
        ax.plot([x_start, x_end], [y, y], color="#DDE1E6", lw=1.0, zorder=1)
    years = [1993, 2000, 2007, 2011, 2023]
    def xp(year):
        return x_start + (year - 1993) / (2023 - 1993) * (x_end - x_start)
    for yr in years:
        x = xp(yr)
        ax.plot([x, x], [0.70, 2.38], color="#F0F1F2", lw=0.8, zorder=1)
        label(ax, x, 0.56, str(yr), size=6.5, color=MUTED, ha="center", va="top")
    addr_segments = [(1993, 2000, "Phoenix AZ"), (2000, 2011, "Austin TX"), (2011, 2023, "Providence RI")]
    for a, b, txt in addr_segments:
        ax.plot([xp(a) + 0.03, xp(b) - 0.03], [y_addr, y_addr], color=GOLD, lw=7, solid_capstyle="round", zorder=2)
        label(ax, (xp(a)+xp(b))/2, y_addr + 0.16, txt, size=6.5, color=GOLD, ha="center", va="bottom")
    job_segments = [(1993, 2000, "construction"), (2000, 2007, "paralegal"), (2007, 2023, "bus driver"), (2023, 2023.7, "paralegal")]
    for a, b, txt in job_segments:
        ax.plot([xp(a) + 0.03, min(xp(b), x_end) - 0.03], [y_job, y_job], color="#3D6FA3", lw=7, solid_capstyle="round", zorder=2)
        label(ax, (xp(a)+min(xp(b), x_end))/2, y_job - 0.18, txt, size=6.3, color="#3D6FA3", ha="center", va="top")
    for yr, txt, col in [(1993, "birth/job", NAVY), (1994, "marriage", TEAL), (1995, "education", BLUE), (2002, "credit", ROSE), (2008, "credit", ROSE), (2016, "credit", ROSE), (2021, "credit", ROSE), (2023, "job", NAVY)]:
        ax.scatter([xp(yr)], [y_evt], s=34, c=col, edgecolors="white", linewidths=0.7, zorder=4)
    label(ax, 7.82, 0.99, "credit events retained as dated state changes", size=6.3, color=ROSE, ha="center", va="bottom")

    # Export footprint
    box(ax, 11.70, 0.62, 3.65, 2.60, PANEL_BLUE, NAVY, radius=0.10)
    label(ax, 11.93, 3.01, "6  Normalized Release Footprint", size=10.2, weight="bold", color=NAVY)
    label(ax, 11.95, 2.76, "manifest 11d0cf58daf037b2", size=6.4, color=MUTED)
    footprint = [
        ("profiles", "1"),
        ("addresses", "3"),
        ("employment", "4"),
        ("events", "15"),
        ("relationships", "spouse | parent | household"),
    ]
    yy = 2.48
    for name, count in footprint:
        box(ax, 11.95, yy - 0.28, 2.96, 0.33, "white", NAVY, lw=0.75, radius=0.045)
        label(ax, 12.10, yy - 0.10, name, size=7.0, weight="bold", color=NAVY, va="center")
        label(ax, 14.78, yy - 0.10, count, size=6.1, color=DARK, ha="right", va="center")
        yy -= 0.39

    # Cross-panel pointers
    arrow(ax, (3.70, 4.84), (4.02, 4.84), color=MUTED)
    arrow(ax, (9.06, 4.76), (9.35, 4.76), color=MUTED)
    arrow(ax, (3.70, 2.25), (4.02, 2.25), color=MUTED)
    arrow(ax, (11.37, 1.45), (11.70, 1.45), color=MUTED)

    fig.savefig(OUT, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    draw()
