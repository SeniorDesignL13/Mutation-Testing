"""Class diagram of the two extension points, Judge and MutationOperator (Figure 9).

Run from docs/fdd:  python charts/classes.py
Writes diagrams/class_core.png at its printed size (6.5 in wide). Placed by hand because the
operator subclasses would otherwise sit in one row too wide for the page. Class and member names
match src/mtlj/judges/base.py and src/mtlj/operators/.
"""

import sys
from pathlib import Path

from matplotlib.patches import Polygon

sys.path.insert(0, str(Path(__file__).parent))
from uml import INK, Canvas  # noqa: E402

OUT = "diagrams/"


def diamond(c, x, y, direction, filled):
    """Aggregation (hollow) or composition (filled) diamond whose tip is at (x, y)."""
    dx, dy = {"left": (-1, 0), "right": (1, 0), "up": (0, 1), "down": (0, -1)}[direction]
    L, W = 2.0, 0.7
    pts = [(x, y), (x - dx * L / 2 - dy * W, y - dy * L / 2 - dx * W),
           (x - dx * L, y - dy * L), (x - dx * L / 2 + dy * W, y - dy * L / 2 + dx * W)]
    c.ax.add_patch(Polygon(pts, closed=True, fc=INK if filled else "white", ec=INK, lw=0.9,
                           zorder=5))
    return x - dx * L, y - dy * L


def line(c, pts, dashed=False):
    xs, ys = zip(*pts)
    c.ax.plot(xs, ys, color=INK, lw=0.9, ls=(0, (4, 2.5)) if dashed else "-", zorder=2)


def generalization(c, parent_x, parent_y, bus_y, children):
    """Shared-target generalization: one hollow triangle at the parent, a bus, and a drop to the
    top of each child. ``children`` is a list of (x, top_y)."""
    xs = [x for x, _ in children]
    line(c, [(min(xs + [parent_x]), bus_y), (max(xs + [parent_x]), bus_y)])
    for x, top in children:
        line(c, [(x, bus_y), (x, top)])
    c.arrow([(parent_x, bus_y), (parent_x, parent_y)], head="-|>")


def core():
    c = Canvas(65, 86)

    # Judge and what it returns.
    jx, jw = 1.5, 32.5
    _, jb, _ = c.class_box(
        jx, 85.0, jw, "Judge", abstract=True,
        attrs=["name, model, version: str", "score_range: ScoreRange", "higher_is_better: bool"],
        methods=["score_raw(input, output, context)", "    : float | RawScore",
                 "cache_settings(): Mapping", "__call__(input, output, context): JudgeResult"],
        abstract_methods=(0, 1))
    rx, rw = 39.0, 24.5
    _, rb, _ = c.class_box(rx, 85.0, rw, "RawScore",
                           attrs=["score: float", "verdict_counts: VerdictCounts?",
                                  "n_claims: int?"])
    _, jrb, _ = c.class_box(rx, rb - 2.5, rw, "JudgeResult",
                            attrs=["score, raw_score: float", "score_range: ScoreRange",
                                   "judge_name, model,", "    version: str",
                                   "verdict_counts: VerdictCounts?", "n_claims: int?"])
    c.arrow([(jx + jw, 80.5), (rx, 80.5)], dashed=True)
    c.text((jx + jw + rx) / 2, 81.6, "returns", size=9, color="#5b6270")
    c.arrow([(jx + jw, 68.5), (rx, 68.5)], dashed=True)
    c.text((jx + jw + rx) / 2, 69.6, "returns", size=9, color="#5b6270")

    cols = [(1.5, 19.0), (22.75, 19.0), (44.0, 19.0)]
    top = jrb - 4.0
    for (x, w), name in zip(cols, ["DeepEvalFaithfulnessJudge", "RagasFaithfulnessJudge",
                                   "CallableJudge"]):
        c.class_box(x, top, w, name)
    generalization(c, jx + jw / 2, jb, top + 1.6, [(x + w / 2, top) for x, w in cols])

    # MutationOperator, its registry and what it returns.
    mx, mw, mtop = 2.5, 30.0, top - 6.5
    _, mb, _ = c.class_box(
        mx, mtop, mw, "MutationOperator", abstract=True,
        attrs=["metadata: OperatorMetadata"],
        methods=["apply(text, context, intensity, seed)", "    : MutationResult",
                 "describe(): dict"],
        abstract_methods=(0, 1))
    gx, gw = 45.0, 19.5
    c.class_box(gx, mtop, gw, "OperatorRegistry",
                methods=["register(cls)", "get(name, **config)", "    : MutationOperator",
                         "names(): list[str]"])
    ay = mtop - 3.0  # level with the registry's empty attribute compartment
    tail = diamond(c, gx, ay, "left", filled=False)
    line(c, [tail, (mx + mw, ay)])
    c.text(mx + mw + 1.0, ay + 0.9, "*", size=10)

    # Concrete operators: three columns, with ReformattingOperator's own subclasses below it.
    grid = [(2.5, 20.0), (23.5, 20.0), (44.5, 20.0)]
    r1 = mb - 4.0
    for (x, w), name in zip(grid, ["EntitySwapOperator", "NumericPerturbationOperator",
                                   "NegationInsertionOperator"]):
        c.class_box(x, r1, w, name)
    r2 = r1 - 6.0
    c.class_box(grid[0][0], r2, grid[0][1], "VerbosityPaddingOperator")
    _, rfb, _ = c.class_box(grid[1][0], r2, grid[1][1], "ReformattingOperator", abstract=True)
    _, plb, _ = c.class_box(grid[2][0], r2, grid[2][1], "SentenceReorderingOperator",
                            stereotype="planned, Sprint 5", planned=True)
    trunk = 23.0  # gutter between the first two columns
    c.arrow([(trunk, r2 + 1.2), (trunk, mb)], head="-|>")
    for bus in (r1 + 1.5, r2 + 1.2):
        line(c, [(grid[0][0] + 10, bus), (grid[2][0] + 10, bus)])
    for x, w in grid:
        line(c, [(x + w / 2, r1 + 1.5), (x + w / 2, r1)])
        line(c, [(x + w / 2, r2 + 1.2), (x + w / 2, r2)])
    r3 = min(rfb, plb) - 3.0
    for (x, w), name in zip(grid, ["ReformatToProseOperator", "ReformatToBulletsOperator",
                                   "ReformatToMarkdownOperator"]):
        c.class_box(x, r3, w, name)
    generalization(c, grid[1][0] + grid[1][1] / 2, rfb, r3 + 1.4,
                   [(x + w / 2, r3) for x, w in grid])

    # What every operator carries and returns.
    r4 = r3 - 6.0
    ox, ow = 2.5, 30.0
    c.class_box(ox, r4, ow, "OperatorMetadata",
                attrs=["name, description: str", "family: OperatorFamily",
                       "expected_direction: ExpectedDirection", "version: int",
                       "parameters: list[ParameterSpec]"])
    resx, resw = 39.0, 24.5
    c.class_box(resx, r4, resw, "MutationResult",
                attrs=["original_text: str", "mutated_text: str", "changed: bool",
                       "details: dict"])
    # Composition (left margin) and the returns dependency (gutter between columns 2 and 3).
    tip_y = mtop - 4.4
    tail = diamond(c, mx, tip_y, "right", filled=True)
    line(c, [tail, (tail[0], r4 - 3.0), (ox, r4 - 3.0)])
    dep_y = mtop - 9.0
    c.arrow([(mx + mw, dep_y), (44.0, dep_y), (44.0, r4)], dashed=True)
    c.text(38.0, dep_y + 1.0, "returns", size=9, color="#5b6270")
    c.save(OUT + "class_core.png")


if __name__ == "__main__":
    core()
