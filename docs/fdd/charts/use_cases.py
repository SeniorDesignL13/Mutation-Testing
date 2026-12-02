"""Use case diagrams (Figures 3, 4 and 5), drawn with the kit in charts/uml.py.

Run from docs/fdd:  python charts/use_cases.py
Writes diagrams/uc_overall.png, diagrams/uc_audit.png and diagrams/uc_review.png.

Oval sizes come from their text, every association line ends exactly on an oval's outline, and each
actor's name sits on the side no line touches (see charts/uml.py for the shared conventions).
Dashed ovals are planned: "(Sprint 5)" for the winter break sprint, "(SD2)" for Senior Design II.
"""

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from uml import Canvas

OUT = "diagrams/"
GAP = 7.5  # between the two columns of ovals, room for a dependency label


def oval_size(c, labels):
    """One width and height that fits every label in ``labels`` inside an ellipse."""
    w = h = 0.0
    for s in labels:
        tw, th = c.measure(s)
        hh = th + 2.8
        ww = tw / math.sqrt(0.89 - (th / hh) ** 2)
        w, h = max(w, ww), max(h, hh)
    return w, h


def column(c, x, top, rows, items, w, h):
    """Draw ``items`` [(label, planned, row)] in a column centred on ``x``; row spacing is
    ``rows``. Returns {label: oval}."""
    ovals = {}
    for label, planned, row in items:
        ovals[label] = c.usecase(x, top - row * rows, label, w, h, planned)
    return ovals


def near_end(oval, point):
    """The end of ``oval`` that faces ``point``. A line from an actor to the near end of each
    oval in a column can't cross any other oval in that column."""
    cx, cy, a, _ = oval
    return (cx - a, cy) if point[0] < cx else (cx + a, cy)


def connect(c, point, ovals):
    for oval in ovals:
        c.line([point, near_end(oval, point)])


def overall():
    """Figure 3: every use case, with what works today and what is planned."""
    c = Canvas(90, 80)
    left = [
        ("Run an audit", False, 0),
        ("Resume an\ninterrupted audit\n(Sprint 5)", True, 1),
        ("Read rates with\nintervals", False, 2),
        ("Wrap a judge\nin an adapter", False, 3),
        ("View a judge profile\n(dashboard, SD2)", True, 4),
        ("Compare two judges\nor versions (SD2)", True, 5),
        ("Inspect a missed\nmutant (SD2)", True, 6),
    ]
    right = [
        ("Gate a prompt change\non audit results\n(SD2 stretch goal)", True, 0),
        ("Configure an audit\n(dataset, judge,\nbattery, N)", False, 1.3),
        ("Review a sample\nof mutants (SD2)", True, 5.5),
    ]
    lw, lh = oval_size(c, [s for s, *_ in left])
    rw, rh = oval_size(c, [s for s, *_ in right])
    h = max(lh, rh)
    rows = h + 1.1
    name_w, _ = c.measure("ML / LLM\nengineer")
    ex = name_w + 2.6
    lx = ex + 6.0 + lw / 2
    rx = lx + lw / 2 + GAP + rw / 2
    top = 6 * rows + 5.5
    c.boundary(
        lx - lw / 2 - 1.5,
        1.0,
        (rx + rw / 2 + 1.5) - (lx - lw / 2 - 1.5),
        top + h / 2 + 1.5 - 1.0,
        "MTLJ judge audit system",
    )
    left_cols = column(c, lx, top, rows, left, lw, h)
    right_cols = column(c, rx, top, rows, right, rw, h)

    hands = c.actor(ex, top - 3 * rows, "ML / LLM\nengineer", side="left")
    connect(c, hands["right"], left_cols.values())
    ax_ = rx + rw / 2 + 6.0
    for label, oval in (
        ("CI pipeline", right_cols[right[0][0]]),
        ("Team\nannotator", right_cols[right[2][0]]),
    ):
        a = c.actor(ax_, oval[1] - 0.9, label, side="below")
        c.line([a["left"], near_end(oval, a["left"])])
    run = left_cols["Run an audit"]
    a = c.actor(lx, top + h / 2 + 7.5, "Judge backend (Ollama or OpenAI API)", side="right")
    c.line([a["bottom"], c.edge(run, a["bottom"])])

    gate, config = right_cols[right[0][0]], right_cols[right[1][0]]
    c.depends(near_end(gate, run[:2]), near_end(run, gate[:2]), "«include»", side=-1)
    start = c.edge(run, (config[0] - config[2], config[1]))
    c.depends(start, near_end(config, start), "«include»", side=1)
    c.save(OUT + "uc_overall.png")


def audit():
    """Figure 4: the parts of running an audit."""
    c = Canvas(90, 90)
    left = [
        ("Choose dataset\n(gold, corpus-v1, file)", False, 0),
        ("Choose operator battery\nand intensities", False, 1),
        ("Set samples, seed,\nconcurrency", False, 2),
        ("Confirm a large run\n(over 1,000 scorings)", False, 3),
        ("Print summary\n(audit show)", False, 4),
        ("Score originals and\nmutants N times", False, 6),
    ]
    right = [
        ("Validate settings\nbefore any call", False, 1),
        ("Generate mutants\nwith provenance", False, 4.6),
        ("Write run directory\nand results.json", False, 5.6),
        ("Answer from response\ncache or fixtures\n(Sprint 5)", True, 6.6),
        ("Retry transient\nfailures", False, 7.6),
    ]
    lw, lh = oval_size(c, [s for s, *_ in left])
    rw, rh = oval_size(c, [s for s, *_ in right])
    h = max(lh, rh)
    rows = h + 0.9
    name_w, _ = c.measure("ML / LLM\nengineer")
    ex = name_w + 2.6
    lx = ex + 6.0 + lw / 2
    rx = lx + lw / 2 + GAP + 1.5 + rw / 2
    top = 7.6 * rows + h / 2 + 9.0
    bottom = top - 7.6 * rows - h / 2 - 3.6  # room for the boundary's name
    c.boundary(
        lx - lw / 2 - 1.5,
        bottom,
        (rx + rw / 2 + 1.5) - (lx - lw / 2 - 1.5),
        top + h / 2 + 1.5 - bottom,
        "Run an audit (detail)",
    )
    left_cols = column(c, lx, top, rows, left, lw, h)
    right_cols = column(c, rx, top, rows, right, rw, h)

    hands = c.actor(ex, top - 3 * rows, "ML / LLM\nengineer", side="left")
    connect(c, hands["right"], left_cols.values())
    score = left_cols[left[5][0]]
    a = c.actor(lx, bottom - 4.5, "Judge backend (Ollama or OpenAI API)", side="right")
    c.line([a["top"], c.edge(score, a["top"])])

    validate = right_cols[right[0][0]]
    for (label, _, _), side in zip(left[:3], (1, 1, -1), strict=False):
        o = left_cols[label]
        start = c.edge(o, (o[0] + 100, o[1]))  # each arrow leaves its oval's right end
        c.depends(start, c.edge(validate, start), "«include»", side=side, t=0.4)
    for (label, _, _), kind, side in zip(
        right[1:], ("«include»", "«include»", "«extend»", "«extend»"), (1, 1, -1, -1), strict=False
    ):
        o = right_cols[label]
        if kind == "«include»":
            start = c.edge(score, o[:2])
            c.depends(start, c.edge(o, start), kind, side=side)
        else:
            start = c.edge(o, score[:2])
            c.depends(start, c.edge(score, start), kind, side=-side)
    c.save(OUT + "uc_audit.png")


def review():
    """Figure 5: the dashboard and the validation study (Senior Design II)."""
    c = Canvas(90, 90)
    study = [
        ("Draw a stratified\nsample (100+ edits)", True, 0),
        ("Compute agreement\n(kappa or alpha)", True, 1),
        ("Fix or drop weak\noperators", True, 2),
    ]
    label_oval = [("Label whether the\nexpected direction holds", True, 0)]
    dash = [
        ("Open a run's\njudge profile", True, 0),
        ("Compare two runs", True, 1),
        ("View dose-response\ncurves", True, 2),
        ("Download results.json", True, 3),
    ]
    explorer = [("Open the mutant\nexplorer", True, 1)]
    lw, lh = oval_size(c, [s for s, *_ in study + dash])
    rw, rh = oval_size(c, [s for s, *_ in label_oval + explorer])
    h = max(lh, rh)
    rows = h + 1.1
    name_w, _ = c.measure("ML / LLM\nengineer")
    ex = name_w + 2.6
    lx = ex + 6.0 + lw / 2
    rx = lx + lw / 2 + GAP + rw / 2
    x0, x1 = lx - lw / 2 - 1.5, rx + rw / 2 + 1.5

    dash_top = 3 * rows + h / 2 + 4.0
    c.boundary(x0, 1.0, x1 - x0, dash_top + h / 2 + 1.5 - 1.0, "Dashboard (SD2)")
    dash_cols = column(c, lx, dash_top, rows, dash, lw, h)
    explorer_cols = column(c, rx, dash_top, rows, explorer, rw, h)
    hands = c.actor(ex, dash_top - 1.5 * rows, "ML / LLM\nengineer", side="left")
    connect(c, hands["right"], dash_cols.values())
    profile, expl = dash_cols[dash[0][0]], explorer_cols[explorer[0][0]]
    start = c.edge(expl, profile[:2])
    c.depends(start, c.edge(profile, start), "«extend»", side=-1)

    study_bottom = dash_top + h / 2 + 4.5
    study_top = study_bottom + 1.5 + 2 * rows + h + 3.5
    c.boundary(x0, study_bottom, x1 - x0, study_top - study_bottom, "Validation study (SD2)")
    first = study_top - 1.5 - h / 2
    study_cols = column(c, lx, first, rows, study, lw, h)
    label_cols = column(c, rx, first, rows, label_oval, rw, h)
    hands = c.actor(ex, first - rows, "Product\nOwner", side="left")
    connect(c, hands["right"], study_cols.values())
    lab = label_cols[label_oval[0][0]]
    a = c.actor(rx + rw / 2 + 6.0, lab[1] - 0.9, "Team\nannotator", side="below")
    c.line([a["left"], near_end(lab, a["left"])])
    c.save(OUT + "uc_review.png")


if __name__ == "__main__":
    overall()
    audit()
    review()
