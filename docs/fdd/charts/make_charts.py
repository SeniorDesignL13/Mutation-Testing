"""Charts for the Final Design Document.

Run from docs/fdd:  python charts/make_charts.py
Writes PNGs into diagrams/. Inputs are the small tables below, taken from the Jira export of
2026-11-10 and the pull requests merged since (see the FDD's project management section).
"""

import math
from datetime import date

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np

OUT = "diagrams/"
INK = "#1f2a44"
MUTED = "#5b6270"
DONE = "#2e6b4f"
ACTIVE = "#3d6fb6"
TODO = "#c9ced8"
# Every chart is drawn at the size it is printed (6.5 in wide), so these sizes are the sizes on
# the page. Arial and these colors match the diagrams (diagrams/_style.iuml, charts/uml.py).
plt.rcParams.update(
    {
        "font.family": "Arial",
        "font.size": 10.5,
        "axes.edgecolor": "#8a94a6",
        "axes.labelcolor": INK,
        "xtick.color": INK,
        "ytick.color": INK,
        "xtick.labelsize": 10.5,
        "ytick.labelsize": 10.5,
        "legend.fontsize": 10.5,
    }
)


def save(fig, name):
    fig.savefig(OUT + name, dpi=300, facecolor="white")
    plt.close(fig)


# --- Epic status (tasks per epic: done, active, to do) as of 2026-11-22 ---------------------
EPICS = [  # (name, done by end of SD1, winter break sprint, later in SD2), Jira backlog 2026-11-30
    ("Infrastructure and Tooling", 8, 1, 0),
    ("Dataset Acquisition", 5, 0, 0),
    ("Core Data Model", 5, 0, 5),
    ("Adapter Layer", 5, 2, 0),
    ("Degrading Operators", 4, 3, 0),
    ("Preserving Operators", 5, 1, 0),
    ("Mutation Engine", 4, 0, 1),
    ("Execution Engine", 7, 2, 0),  # Ollama (MTLJ-92) moved to Sprint 5 to be rebuilt
    ("Analysis and Statistics", 9, 1, 0),
    ("Command Line Interface", 2, 1, 1),
    ("Dashboard", 1, 0, 7),
    ("Validation Study", 0, 2, 4),
    ("Empirical Audit", 1, 3, 2),
    ("Documentation", 4, 1, 0),
]


def epic_status():
    fig, ax = plt.subplots(figsize=(6.5, 4.6), layout="constrained")
    names = [e[0] for e in EPICS][::-1]
    d, a, t = (np.array([e[i] for e in EPICS][::-1]) for i in (1, 2, 3))
    y = np.arange(len(names))
    ax.barh(y, d, color=DONE, label="Done")
    ax.barh(y, a, left=d, color=ACTIVE, label="Winter break sprint (Sprint 5)")
    ax.barh(y, t, left=d + a, color=TODO, label="Later in Senior Design II")
    for i in range(len(names)):
        ax.text(
            d[i] + a[i] + t[i] + 0.15,
            i,
            f"{d[i]}/{d[i] + a[i] + t[i]}",
            va="center",
            fontsize=10.5,
            color=MUTED,
        )
    ax.set_yticks(y, names)
    ax.set_xlabel("Tasks")
    ax.set_xlim(0, 12.5)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(
        loc="upper center",
        bbox_to_anchor=(0.4, -0.13),
        ncol=3,
        frameon=False,
        handlelength=1.2,
        columnspacing=1.2,
    )
    save(fig, "chart_epics.png")


# --- Sprint velocity -------------------------------------------------------------------
SPRINTS = [("Sprint 1", 41, 26), ("Sprint 2", 89, 52), ("Sprint 3", 83, 76), ("Sprint 4", 94, 52)]


def velocity():
    fig, ax = plt.subplots(figsize=(6.5, 3.3), layout="constrained")
    x = np.arange(len(SPRINTS))
    planned = [s[1] for s in SPRINTS]
    done = [s[2] for s in SPRINTS]
    ax.bar(x - 0.18, planned, 0.36, color=TODO, label="Committed")
    ax.bar(x + 0.18, done, 0.36, color=DONE, label="Completed")
    for i in x:
        ax.text(i - 0.18, planned[i] + 1.5, str(planned[i]), ha="center", fontsize=10.5)
        ax.text(i + 0.18, done[i] + 1.5, str(done[i]), ha="center", fontsize=10.5)
    ax.set_xticks(x, [s[0] for s in SPRINTS])
    ax.set_ylabel("Story points")
    ax.set_ylim(0, 100)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, loc="upper left")
    save(fig, "chart_velocity.png")


# --- Timeline -------------------------------------------------------------------------------
TIMELINE = [
    (
        "S1",
        date(2026, 9, 29),
        date(2026, 10, 13),
        "done",
        "Setup, corpus survey, interfaces, feasibility study",
    ),
    (
        "S2",
        date(2026, 10, 13),
        date(2026, 10, 27),
        "done",
        "Models, loader, corpus freeze, adapters, first operators",
    ),
    (
        "S3",
        date(2026, 10, 27),
        date(2026, 11, 10),
        "done",
        "DeepEval adapter, runner, cache, retries, all core statistics, CLI",
    ),
    (
        "S4",
        date(2026, 11, 10),
        date(2026, 12, 11),
        "done",
        "Ragas, pilots, negation, resumption, rate limits, FDD",
    ),
    (
        "S5",
        date(2026, 12, 12),
        date(2027, 1, 11),
        "now",
        "Winter break: pilot fixes, Ollama backend, first full audit, findings",
    ),
    (
        "S6",
        date(2027, 1, 12),
        date(2027, 1, 26),
        "sd2",
        "Database, results API, dashboard layout, presentation",
    ),
    ("S7", date(2027, 1, 26), date(2027, 2, 9), "sd2", "Profile view, first review round"),
    (
        "S8",
        date(2027, 2, 9),
        date(2027, 2, 23),
        "sd2",
        "Comparison view, second review round, agreement",
    ),
    (
        "S9",
        date(2027, 2, 23),
        date(2027, 3, 9),
        "sd2",
        "Operator validation scores, fix or drop weak operators",
    ),
    (
        "S10",
        date(2027, 3, 9),
        date(2027, 3, 30),
        "sd2",
        "Re-run the full audit with validated operators",
    ),
    ("S11", date(2027, 3, 30), date(2027, 4, 13), "sd2", "Final analysis, extra dashboard views"),
    (
        "S12",
        date(2027, 4, 13),
        date(2027, 4, 24),
        "sd2",
        "Findings write-up, README, final documents",
    ),
]
COLORS = {"done": DONE, "now": ACTIVE, "sd2": TODO}  # same meaning and colors as the epic chart


def timeline():
    import textwrap

    fig, ax = plt.subplots(figsize=(6.5, 5.4), layout="constrained")
    rows = TIMELINE[::-1]
    for i, (_name, start, end, kind, _focus) in enumerate(rows):
        ax.barh(i, (end - start).days, left=mdates.date2num(start), color=COLORS[kind], height=0.6)
    labels = [f"{name}  " + "\n".join(textwrap.wrap(focus, 34)) for name, *_, focus in rows]
    ax.set_yticks(range(len(rows)), labels, fontsize=10)
    for tick in ax.get_yticklabels():
        tick.set_linespacing(1.0)
    ax.xaxis_date()
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b\n%Y"))
    ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.set_xlim(mdates.date2num(date(2026, 9, 22)), mdates.date2num(date(2027, 5, 1)))
    ax.set_ylim(-0.6, len(rows) - 0.4)
    due = mdates.date2num(date(2026, 12, 1))
    ax.axvline(due, color="#b3304d", lw=1.2, ls="--")
    ax.text(due + 3, len(rows) - 1, "FDD due", color="#b3304d", fontsize=10, va="center")
    ax.spines[["top", "right"]].set_visible(False)
    handles = [plt.Rectangle((0, 0), 1, 1, color=COLORS[k]) for k in ("done", "now", "sd2")]
    ax.legend(
        handles,
        ["Done", "Winter break sprint (Sprint 5)", "Senior Design II"],
        loc="lower left",
        bbox_to_anchor=(0.01, 0.0),
        frameon=True,
        framealpha=1,
        edgecolor="none",
    )
    save(fig, "chart_timeline.png")


# --- UI palette with WCAG contrast -----------------------------------------------------------
PALETTE = [
    ("Ink", "#1f2a44", "Headings, body text, primary button"),
    ("Muted text", "#5b6270", "Captions, axis labels, secondary text"),
    ("Page", "#f4f5f0", "Page background"),
    ("Surface", "#ffffff", "Cards and tables"),
    ("Good", "#2e6b4f", "Detection rates, judge behaving as expected"),
    ("Weak spot", "#b3304d", "Spurious sensitivity, missed mutants"),
    ("Caution", "#8a5a00", "Penalized label text"),
    ("Interval band", "#f3d6dc", "Shaded 95% interval behind a curve"),
]


def luminance(hex_color):
    rgb = [int(hex_color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def palette():
    fig, ax = plt.subplots(figsize=(6.5, 2.9), layout="constrained")
    ax.axis("off")
    ax.set_xlim(0, 4)
    ax.set_ylim(0, 2)
    for i, (name, hx, _use) in enumerate(PALETTE):
        col, row = i % 4, 1 - i // 4
        ax.add_patch(
            plt.Rectangle((col + 0.05, row + 0.42), 0.9, 0.52, color=hx, ec="#c9ced8", lw=0.8)
        )
        on_page = contrast(hx, "#f4f5f0")
        ax.text(col + 0.05, row + 0.30, name, fontsize=10.5, weight="bold", color=INK)
        ax.text(col + 0.05, row + 0.13, f"{hx}  ·  {on_page:.1f}:1", fontsize=10, color=MUTED)
    save(fig, "chart_palette.png")
    return [(n, hx, contrast(hx, "#ffffff"), contrast(hx, "#f4f5f0")) for n, hx, _ in PALETTE]


# --- Dose-response illustration ------------------------------------------------------------
def dose_response():
    alpha, r = 0.05, 0.10
    d = np.linspace(0.01, 1, 300)
    fig, ax = plt.subplots(figsize=(6.5, 3.4), layout="constrained")
    for onset, b, label, color in [
        (0.25, 3, "Responds early (onset 0.25)", DONE),
        (0.6, 3, "Responds late (onset 0.60)", ACTIVE),
    ]:
        er = 1 / (1 + np.exp(-(math.log(r / (1 - r)) + b * np.log(d / onset))))
        ax.plot(d, alpha + (1 - alpha) * er, color=color, lw=2, label=label)
        ax.plot([onset], [alpha + (1 - alpha) * r], "o", color=color)
    ax.axhline(alpha, color="#b3304d", ls="--", lw=1)
    ax.text(0.99, alpha + 0.02, "chance (α = 0.05)", ha="right", fontsize=10, color="#b3304d")  # noqa: RUF001 (the Greek alpha is meant)
    ax.axhline(alpha + (1 - alpha) * r, color=MUTED, ls=":", lw=1)
    ax.text(0.01, alpha + (1 - alpha) * r + 0.02, "onset level (14.5%)", fontsize=10, color=MUTED)
    ax.set_xlabel("Operator intensity")
    ax.set_ylabel("Hit rate")
    ax.set_ylim(0, 1)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, loc="upper left")
    save(fig, "chart_dose_response.png")


# --- Tests by area ---------------------------------------------------------------------------


def tests_chart(counts):
    fig, ax = plt.subplots(figsize=(6.5, 3.2), layout="constrained")
    names = list(counts)[::-1]
    vals = [counts[n] for n in names]
    ax.barh(names, vals, color=DONE)
    for i, v in enumerate(vals):
        ax.text(v + 4, i, str(v), va="center", fontsize=10.5)
    ax.set_xlabel("Passing tests (CI run on main, 2026-11-19)")
    ax.spines[["top", "right"]].set_visible(False)
    save(fig, "chart_tests.png")


# --- Budget ---------------------------------------------------------------------------------
# The only money spent is Ethan's $10 of OpenAI calls for the feasibility study. There is no
# budget for Senior Design II: every audit runs on local models on the Senior Design lab PCs.
BUDGET = [  # (item, spent in SD1, planned for SD2), US dollars
    ("OpenAI API (feasibility study)", 10, 0),
    ("Local models (Ollama, lab PCs)", 0, 0),
    ("Hosting (GitHub Pages)", 0, 0),
    ("GitHub, Actions", 0, 0),
    ("Jira, Confluence", 0, 0),
    ("Figma, Discord", 0, 0),
]


def budget():
    fig, ax = plt.subplots(figsize=(6.5, 3.0), layout="constrained")
    names = [b[0] for b in BUDGET][::-1]
    spent = np.array([b[1] for b in BUDGET][::-1])
    planned = np.array([b[2] for b in BUDGET][::-1])
    y = np.arange(len(names))
    ax.barh(y, spent, color=DONE, label="Spent in Senior Design I")
    ax.barh(y, planned, left=spent, color=TODO, label="Planned for Senior Design II")
    for i in range(len(names)):
        # "\$" keeps Matplotlib from reading a pair of dollar signs as math.
        label = f"\\${spent[i]} spent, \\${planned[i]} planned" if spent[i] else "$0 (free)"
        ax.text(spent[i] + planned[i] + 0.3, i, label, va="center", fontsize=10.5, color=MUTED)
    ax.set_yticks(y, names)
    ax.set_xlabel("US dollars")
    ax.set_xlim(0, 20)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, loc="lower right")
    save(fig, "chart_budget.png")


if __name__ == "__main__":
    import json
    import sys

    epic_status()
    velocity()
    timeline()
    budget()
    dose_response()
    for row in palette():
        print("palette", row[0], row[1], f"white {row[2]:.2f}", f"page {row[3]:.2f}")
    if len(sys.argv) > 1:
        with open(sys.argv[1]) as f:
            per_file = json.load(f)
        areas = {}
        names = {
            "engine": "Engine",
            "data": "Data",
            "operators": "Operators",
            "judges": "Judges",
            "stats": "Statistics",
            "cli": "CLI",
            "api": "API",
        }
        for path, n in per_file.items():
            parts = path.split("/")
            key = (
                names.get(parts[1], "Repository checks") if len(parts) > 2 else "Repository checks"
            )
            areas[key] = areas.get(key, 0) + n
        print("areas", areas, sum(areas.values()))
        tests_chart(areas)
