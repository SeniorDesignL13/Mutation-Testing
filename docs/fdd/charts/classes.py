"""Class diagrams: the Judge and MutationOperator interfaces (Figure 9) and the data models
(Figure 10), drawn with the kit in charts/uml.py so both use the same symbols.

Run from docs/fdd:  python charts/classes.py
Writes diagrams/class_core.png and diagrams/class_data.png. Class and member names match
src/mtlj/judges/base.py, src/mtlj/operators/, src/mtlj/data/ and src/mtlj/engine/.
No line crosses another line or a box: shared generalization lines meet at junctions, and the
lines that would cross the operator tree run in the margins.
"""

import sys
from pathlib import Path

from matplotlib.patches import Polygon

sys.path.insert(0, str(Path(__file__).parent))
from uml import INK, MUTED, Canvas

OUT = "diagrams/"


def diamond(c, x, y, direction, filled, length=1.8):
    """Aggregation (hollow) or composition (filled) diamond whose tip, pointing ``direction``,
    touches the owning class at (x, y). Returns the other end, where the line starts."""
    dx, dy = {"left": (-1, 0), "right": (1, 0), "up": (0, 1), "down": (0, -1)}[direction]
    w = 0.65
    pts = [
        (x, y),
        (x - dx * length / 2 - dy * w, y - dy * length / 2 - dx * w),
        (x - dx * length, y - dy * length),
        (x - dx * length / 2 + dy * w, y - dy * length / 2 + dx * w),
    ]
    c.ax.add_patch(
        Polygon(pts, closed=True, fc=INK if filled else "white", ec=INK, lw=0.9, zorder=5)
    )
    return x - dx * length, y - dy * length


def tree(c, parent_x, parent_y, bus_y, children):
    """Generalization: one hollow triangle under the parent, a bus, a drop to each child."""
    xs = [x for x, _ in children]
    c.line([(min([*xs, parent_x]), bus_y), (max([*xs, parent_x]), bus_y)])
    for x, top in children:
        c.line([(x, bus_y), (x, top)])
    c.arrow([(parent_x, bus_y), (parent_x, parent_y)], head="-|>")


def note(c, x, y, s, ha="center"):
    c.text(x, y, s, size=c.font - 1, color=MUTED, ha=ha)


GRID = [(2.0, 21.4), (24.0, 21.4), (46.0, 21.4)]  # three columns of subclasses
CENTRES = [x + w / 2 for x, w in GRID]
GUTTER_L, GUTTER_R = 0.8, 68.4


def core():
    c = Canvas(72, 92, font=10)
    # --- Judge, what it returns, and its three adapters ------------------------------------
    jx, jw, top = 2.0, 34.0, 90.0
    _, jb, _ = c.class_box(
        jx,
        top,
        jw,
        "Judge",
        abstract=True,
        attrs=["name, model, version: str", "score_range: ScoreRange", "higher_is_better: bool"],
        methods=[
            "score_raw(input, output, context)",
            "    : float | RawScore",
            "cache_settings(): Mapping",
            "__call__(input, output, context): JudgeResult",
        ],
        abstract_methods=(0, 1),
    )
    rx, rw = 42.0, 25.4
    _, rb, _ = c.class_box(
        rx,
        top,
        rw,
        "RawScore",
        attrs=["score: float", "verdict_counts: VerdictCounts?", "n_claims: int?"],
    )
    _, jrb, _ = c.class_box(
        rx,
        rb - 2.5,
        rw,
        "JudgeResult",
        attrs=[
            "score, raw_score: float",
            "score_range: ScoreRange",
            "judge_name, model,",
            "    version: str",
            "verdict_counts: VerdictCounts?",
            "n_claims: int?",
        ],
    )
    for y in (top - 4.4, rb - 6.0):
        c.arrow([(jx + jw, y), (rx, y)], dashed=True)
        note(c, (jx + jw + rx) / 2, y + 0.9, "returns")
    row = jrb - 4.0
    for (x, w), name in zip(
        GRID, ["DeepEvalFaithfulnessJudge", "RagasFaithfulnessJudge", "CallableJudge"], strict=False
    ):
        c.class_box(x, row, w, name)
    tree(c, jx + jw / 2, jb, row + 1.6, [(cx, row) for cx in CENTRES])

    # --- MutationOperator and the registry that holds operators ----------------------------
    mx, mw, mtop = 2.0, 31.0, row - 7.0
    _, mb, _ = c.class_box(
        mx,
        mtop,
        mw,
        "MutationOperator",
        abstract=True,
        attrs=["metadata: OperatorMetadata"],
        methods=[
            "apply(text, context, intensity, seed)",
            "    : MutationResult",
            "describe(): dict",
        ],
        abstract_methods=(0, 1),
    )
    gx, gw = 45.0, 22.4
    _, gb, _ = c.class_box(
        gx,
        mtop,
        gw,
        "OperatorRegistry",
        methods=["register(cls)", "get(name): MutationOperator", "names(): list[str]"],
    )
    head_y = mtop - 1.3  # aggregation runs header to header
    tail = diamond(c, gx, head_y, "right", filled=False)
    c.line([(mx + mw, head_y), tail])
    note(c, mx + mw + 1.0, head_y + 0.9, "*")

    # --- concrete operators -------------------------------------------------------------------
    r1 = mb - 4.2
    for (x, w), name in zip(
        GRID,
        ["EntitySwapOperator", "NumericPerturbationOperator", "NegationInsertionOperator"],
        strict=False,
    ):
        c.class_box(x, r1, w, name)
    r2 = r1 - 6.2
    c.class_box(GRID[0][0], r2, GRID[0][1], "VerbosityPaddingOperator")
    _, rfb, _ = c.class_box(GRID[1][0], r2, GRID[1][1], "ReformattingOperator", abstract=True)
    _, plb, _ = c.class_box(
        GRID[2][0],
        r2,
        GRID[2][1],
        "SentenceReorderingOperator",
        stereotype="planned, Sprint 5",
        planned=True,
    )
    trunk = (GRID[0][0] + GRID[0][1] + GRID[1][0]) / 2  # gutter between columns 1 and 2
    bus1, bus2 = r1 + 1.6, r2 + 1.6
    for bus, rtop in ((bus1, r1), (bus2, r2)):
        c.line([(CENTRES[0], bus), (CENTRES[2], bus)])
        for cx in CENTRES:
            c.line([(cx, bus), (cx, rtop)])
    c.arrow([(trunk, bus2), (trunk, mb)], head="-|>")
    r3 = min(rfb, plb) - 3.4
    for (x, w), name in zip(
        GRID,
        ["ReformatToProseOperator", "ReformatToBulletsOperator", "ReformatToMarkdownOperator"],
        strict=False,
    ):
        c.class_box(x, r3, w, name)
    tree(c, CENTRES[1], rfb, r3 + 1.6, [(cx, r3) for cx in CENTRES])

    # --- what every operator carries (left margin) and returns (right margin) --------------
    r4 = r3 - 6.4
    ox, ow = 2.0, 31.0
    c.class_box(
        ox,
        r4,
        ow,
        "OperatorMetadata",
        attrs=[
            "name, description: str",
            "family: OperatorFamily",
            "expected_direction: ExpectedDirection",
            "version: int",
            "parameters: list[ParameterSpec]",
        ],
    )
    resx, resw = 42.0, 25.4
    c.class_box(
        resx,
        r4,
        resw,
        "MutationResult",
        attrs=["original_text: str", "mutated_text: str", "changed: bool", "details: dict"],
    )
    tip_y = mtop - 4.4
    tail = diamond(c, mx, tip_y, "right", filled=True, length=1.0)
    c.line([tail, (GUTTER_L, tip_y), (GUTTER_L, r4 - 1.3), (ox, r4 - 1.3)])
    # The registry is shorter than MutationOperator, so this line passes under it.
    dep_y = (gb + mb) / 2
    c.arrow(
        [(mx + mw, dep_y), (GUTTER_R, dep_y), (GUTTER_R, r4 - 1.3), (resx + resw, r4 - 1.3)],
        dashed=True,
    )
    note(c, (mx + mw + gx) / 2, dep_y - 0.9, "returns")
    c.save(OUT + "class_core.png")


def data():
    c = Canvas(66, 80, font=10)
    x_left, w_left, x_right, w_right, top = 2.0, 28.6, 38.6, 27.0, 78.0
    _, gb, _ = c.class_box(
        x_left,
        top,
        w_left,
        "GenerationResult",
        attrs=[
            "originals: list[DatasetRecord]",
            "mutants: list[Mutant]",
            "skipped: list[SkippedMutant]",
            "base_seed: int",
            "battery: dict[str, list[float]]",
        ],
    )
    _, sb, _ = c.class_box(
        x_right,
        top,
        w_right,
        "RunSummary",
        attrs=[
            "judge_name, model, version: str",
            "samples, total, ok, errors: int",
            "cache_hits, cache_misses: int",
            "retries, retried, gave_up: int",
            "elapsed_s: float",
        ],
    )
    mtop = gb - 6.0
    _, mb, _ = c.class_box(
        x_left,
        mtop,
        w_left,
        "Mutant",
        attrs=[
            "mutant_id, record_id: str",
            "operator_name: str",
            "operator_version: int",
            "operator_family: OperatorFamily",
            "intensity: float",
            "parameters: Mapping[str, float]",
            "seed: int",
            "expected_direction: ExpectedDirection",
            "original_text, mutated_text: str",
            "changed: bool",
            "details: Mapping",
        ],
        methods=["regenerate(record): Mutant"],
    )
    _, eb, _ = c.class_box(
        x_right,
        mtop,
        w_right,
        "Evaluation",
        attrs=[
            "kind: original | mutant",
            "target_id, record_id: str",
            "sample_index: int",
            "judge_name, model, version: str",
            "status: ok | error",
            "score, raw_score: float?",
            "verdict_yes, verdict_borderline,",
            "    verdict_no, n_claims: int?",
            "latency_ms: float",
            "cached: bool",
            "attempts: int",
            "operator_name, intensity",
            "error_type, error, error_kind",
        ],
    )
    dtop = min(mb, eb) - 8.0
    _, _db, _ = c.class_box(
        x_left,
        dtop,
        w_left,
        "DatasetRecord",
        attrs=[
            "record_id: str",
            "source_dataset: str",
            "question: str",
            "context: list[Passage]",
            "answer: str",
            "metadata: dict",
        ],
    )
    ptop = dtop - 6.5
    c.class_box(
        x_right + 6.0,
        ptop,
        w_right - 6.0,
        "Passage",
        attrs=["passage_id: str", "text: str", "title: str?"],
    )

    # GenerationResult holds the originals and the mutants.
    tail = diamond(c, x_left + 8.0, gb, "up", filled=False)
    c.line([tail, (x_left + 8.0, mtop)])
    tail = diamond(c, x_left, top - 1.3, "right", filled=False, length=1.0)
    c.line([tail, (0.6, top - 1.3), (0.6, dtop - 1.3), (x_left, dtop - 1.3)])
    # RunSummary counts the Evaluations.
    c.arrow([(x_right + w_right / 2, sb), (x_right + w_right / 2, mtop)], dashed=True)
    note(c, x_right + w_right / 2 + 1.0, (sb + mtop) / 2, "counts", ha="left")
    # An Evaluation scores a Mutant (or an original record).
    y = mtop - 4.0
    c.arrow([(x_right, y), (x_left + w_left, y)])
    note(c, (x_left + w_left + x_right) / 2, y + 0.9, "target_id")
    note(c, x_right - 0.4, y - 0.9, "0..*", ha="right")
    note(c, x_left + w_left + 0.4, y - 0.9, "0..1", ha="left")
    # Each Mutant and each Evaluation points at one DatasetRecord.
    x = x_left + 22.0
    c.arrow([(x, mb), (x, dtop)])
    note(c, x + 0.6, (mb + dtop) / 2, "record_id", ha="left")
    note(c, x - 0.6, mb - 1.0, "0..*", ha="right")
    note(c, x - 0.6, dtop + 1.0, "1", ha="right")
    ex = x_right + 4.0
    y2 = dtop - 1.3
    c.arrow([(ex, eb), (ex, y2), (x_left + w_left, y2)])
    note(c, (x_left + w_left + ex) / 2, y2 + 0.9, "record_id")
    note(c, ex + 0.6, eb - 1.0, "0..*", ha="left")
    note(c, x_left + w_left + 0.4, y2 - 0.9, "1", ha="left")
    # A DatasetRecord is made of its passages.
    y3 = ptop - 1.3
    tail = diamond(c, x_left + w_left, y3, "left", filled=True)
    c.line([tail, (x_right + 6.0, y3)])
    note(c, x_right + 5.6, y3 + 0.9, "1..*", ha="right")
    c.save(OUT + "class_data.png")


if __name__ == "__main__":
    core()
    data()
