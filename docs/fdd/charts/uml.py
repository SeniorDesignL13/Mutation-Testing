"""Drawing kit for the hand-placed UML figures (use cases, architecture, deployment, classes).

Figures are drawn at the size they are printed, so font sizes are the sizes on the page. One data
unit is 0.1 inch. Colors and font match diagrams/_style.iuml.

The same symbols mean the same thing in every figure:

* a dashed outline (use case, component, class, node, transition) means planned, not built;
* a solid line is an association, a solid arrow a dependency or data flow, a dashed arrow a
  «include», «extend» or "returns" dependency, a hollow triangle inheritance, a diamond
  aggregation (hollow) or composition (filled);
* an actor's name sits on the side of the stick figure that no line touches;
* every dependency label sits beside its own arrow, along it, never on top of it.
"""

import math

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Ellipse, FancyBboxPatch, Polygon, Rectangle

INK = "#33415c"
TITLE = "#1f2a44"
FILL = "#eef3fa"
FRAME = "#8a94a6"
STORE = "#f1f1f1"
MUTED = "#5b6270"
DASH = (0, (4, 2.5))
FONT = 10.5
plt.rcParams.update({"font.family": "Arial"})


class Canvas:
    def __init__(self, width_units, height_units, font=FONT):
        self.font = font
        self.fig = plt.figure(figsize=(width_units / 10, height_units / 10), dpi=300)
        self.ax = self.fig.add_axes([0, 0, 1, 1])
        self.ax.set_xlim(0, width_units)
        self.ax.set_ylim(0, height_units)
        self.ax.axis("off")
        self._renderer = self.fig.canvas.get_renderer()

    def text(self, x, y, s, size=None, **kw):
        kw.setdefault("color", TITLE)
        kw.setdefault("ha", "center")
        kw.setdefault("va", "center")
        kw.setdefault("zorder", 6)
        return self.ax.text(x, y, s, fontsize=size or self.font, linespacing=1.15, **kw)

    def measure(self, s, size=None, **kw):
        """Width and height of ``s`` in data units."""
        t = self.ax.text(0, 0, s, fontsize=size or self.font, linespacing=1.15, **kw)
        box = t.get_window_extent(self._renderer)
        t.remove()
        return box.width / self.fig.dpi * 10, box.height / self.fig.dpi * 10

    # -- containers ------------------------------------------------------------------------
    def package(self, x, y, w, h, title):
        """Package frame (x, y is the bottom-left corner) with a tab sized to its name."""
        tw, _ = self.measure(title, weight="bold")
        tab_w = tw + 1.6
        self.ax.add_patch(Rectangle((x, y), w, h, fc="none", ec=FRAME, lw=1.1, zorder=1))
        self.ax.add_patch(
            Polygon(
                [(x, y + h), (x, y + h + 2.2), (x + tab_w, y + h + 2.2), (x + tab_w + 1.0, y + h)],
                closed=True,
                fc="white",
                ec=FRAME,
                lw=1.1,
                zorder=1,
            )
        )
        self.text(x + 0.8, y + h + 1.1, title, weight="bold", ha="left")
        return x + tab_w + 1.0  # where the tab ends, so arrows can avoid it

    def boundary(self, x, y, w, h, title):
        """Use case system boundary, its name in the bottom-right corner."""
        self.ax.add_patch(
            FancyBboxPatch(
                (x, y),
                w,
                h,
                boxstyle="round,pad=0,rounding_size=1",
                fc="#f8fafc",
                ec=FRAME,
                lw=1.1,
                zorder=0,
            )
        )
        self.text(x + w - 1, y + 1.2, title, size=self.font + 1, weight="bold", ha="right")

    def node(self, x, y, w, h, title, depth=1.2, planned=False):
        """UML node (a 3D box) with its name at the top."""
        ls = DASH if planned else "-"
        kw = dict(closed=True, fc="white", ec=FRAME, lw=1.1, ls=ls, zorder=1)
        self.ax.add_patch(
            Polygon(
                [
                    (x, y + h),
                    (x + depth, y + h + depth),
                    (x + w + depth, y + h + depth),
                    (x + w, y + h),
                ],
                **kw,
            )
        )
        self.ax.add_patch(
            Polygon(
                [
                    (x + w, y),
                    (x + w + depth, y + depth),
                    (x + w + depth, y + h + depth),
                    (x + w, y + h),
                ],
                **kw,
            )
        )
        self.ax.add_patch(Rectangle((x, y), w, h, fc="white", ec=FRAME, lw=1.1, ls=ls, zorder=1))
        self.text(x + w / 2, y + h - 1.4, title, weight="bold")

    def service(self, x, y, w, h, title):
        """External service (GitHub, OpenAI): a rounded frame with its name at the top."""
        self.ax.add_patch(
            FancyBboxPatch(
                (x, y),
                w,
                h,
                boxstyle="round,pad=0,rounding_size=2.0",
                fc="#f8fafc",
                ec=FRAME,
                lw=1.1,
                zorder=1,
            )
        )
        if title:
            self.text(x + w / 2, y + h - 1.4, title, weight="bold")

    # -- elements --------------------------------------------------------------------------
    def component(self, cx, cy, w, h, label, planned=False):
        """UML component box centred on (cx, cy), with the component icon top right."""
        x, y = cx - w / 2, cy - h / 2
        self.ax.add_patch(
            FancyBboxPatch(
                (x, y),
                w,
                h,
                boxstyle="round,pad=0,rounding_size=0.6",
                fc="white" if planned else FILL,
                ec=INK,
                lw=1.0,
                ls=DASH if planned else "-",
                zorder=3,
            )
        )
        ix, iy = x + w - 2.3, y + h - 1.5
        self.ax.add_patch(Rectangle((ix, iy), 1.5, 1.0, fc="white", ec=INK, lw=0.7, zorder=4))
        for dy in (0.18, 0.58):
            self.ax.add_patch(
                Rectangle((ix - 0.3, iy + dy), 0.6, 0.25, fc="white", ec=INK, lw=0.7, zorder=4)
            )
        tw, th = self.measure(label)
        if tw + 1.0 > w or th + 1.6 > h:
            print(f"  component text too big: {label!r} ({tw:.1f}x{th:.1f} in {w}x{h})")
        self.text(cx, cy - (0.3 if h > 5 else 0), label)
        return x, y, w, h

    def database(self, cx, cy, w, h, label, planned=False):
        """Cylinder centred on (cx, cy)."""
        x, y, rim = cx - w / 2, cy - h / 2, 1.2
        fc = "white" if planned else STORE
        ls = DASH if planned else "-"
        self.ax.add_patch(Rectangle((x, y + rim / 2), w, h - rim, fc=fc, ec="none", zorder=3))
        self.ax.plot([x, x], [y + rim / 2, y + h - rim / 2], color=INK, lw=1.0, ls=ls, zorder=3)
        self.ax.plot(
            [x + w, x + w], [y + rim / 2, y + h - rim / 2], color=INK, lw=1.0, ls=ls, zorder=3
        )
        self.ax.add_patch(
            Ellipse((cx, y + rim / 2), w, rim, fc=fc, ec=INK, lw=1.0, ls=ls, zorder=2)
        )
        self.ax.add_patch(
            Ellipse((cx, y + h - rim / 2), w, rim, fc=fc, ec=INK, lw=1.0, ls=ls, zorder=4)
        )
        self.text(cx, cy - rim / 3, label)

    def folder(self, cx, cy, w, h, label):
        x, y = cx - w / 2, cy - h / 2
        self.ax.add_patch(
            Polygon(
                [
                    (x, y),
                    (x, y + h + 1.0),
                    (x + w * 0.35, y + h + 1.0),
                    (x + w * 0.42, y + h),
                    (x + w, y + h),
                    (x + w, y),
                ],
                closed=True,
                fc=STORE,
                ec=INK,
                lw=1.0,
                zorder=3,
            )
        )
        self.text(cx, cy, label)

    def actor(self, x, y, label, side="below"):
        """Stick figure: head at (x, y + 2.2), hands at y + 0.9, feet at y - 2. The name goes on
        ``side`` (left, right, below), which should be the side no line touches."""
        kw = dict(color=INK, lw=1.1, zorder=4)
        self.ax.add_patch(plt.Circle((x, y + 2.2), 0.65, fc="white", ec=INK, lw=1.1, zorder=4))
        self.ax.plot([x, x], [y + 1.55, y - 0.6], **kw)
        self.ax.plot([x - 1.1, x + 1.1], [y + 0.9, y + 0.9], **kw)
        self.ax.plot([x, x - 0.9], [y - 0.6, y - 2.0], **kw)
        self.ax.plot([x, x + 0.9], [y - 0.6, y - 2.0], **kw)
        if side == "below":
            self.text(x, y - 2.5, label, va="top")
        elif side == "left":
            self.text(x - 1.8, y + 0.4, label, ha="right")
        else:
            self.text(x + 1.8, y + 0.4, label, ha="left")
        return {
            "left": (x - 1.1, y + 0.9),
            "right": (x + 1.1, y + 0.9),
            "top": (x, y + 2.85),
            "bottom": (x, y - 2.0),
        }

    def usecase(self, cx, cy, label, w, h, planned=False):
        """Use case oval; returns it as (cx, cy, half-width, half-height) for ``edge``."""
        self.ax.add_patch(
            Ellipse(
                (cx, cy),
                w,
                h,
                fc="white" if planned else FILL,
                ec=INK,
                lw=1.0,
                ls=DASH if planned else "-",
                zorder=2,
            )
        )
        tw, th = self.measure(label)
        # The text block must fit inside the ellipse, not just its bounding box.
        if (tw / w) ** 2 + (th / h) ** 2 > 0.92:
            print(f"  use case text too big for its oval: {label!r}")
        self.text(cx, cy, label, zorder=3)
        return (cx, cy, w / 2, h / 2)

    @staticmethod
    def edge(oval, toward):
        """The point on ``oval``'s outline in the direction of ``toward``."""
        cx, cy, a, b = oval
        dx, dy = toward[0] - cx, toward[1] - cy
        t = 1 / math.sqrt((dx / a) ** 2 + (dy / b) ** 2)
        return cx + t * dx, cy + t * dy

    def class_box(
        self,
        x,
        top,
        w,
        name,
        attrs=(),
        methods=(),
        abstract=False,
        stereotype=None,
        planned=False,
        abstract_methods=(),
    ):
        """UML class with name, attribute and method compartments; (x, top) is its top-left.
        Returns (x, bottom, w). Abstract names and methods are in italics, as in UML."""
        line, pad = self.font * 0.155, 0.55
        head = 2.6 + (1.5 if stereotype else 0)
        h = head
        if attrs or methods:
            h += (len(attrs) * line + 2 * pad) if attrs else 0.8
            h += (len(methods) * line + 2 * pad) if methods else 0
        y = top - h
        ls = DASH if planned else "-"
        self.ax.add_patch(
            FancyBboxPatch(
                (x, y),
                w,
                h,
                boxstyle="round,pad=0,rounding_size=0.5",
                fc="white" if planned else "#f7f9fc",
                ec=INK,
                lw=1.0,
                ls=ls,
                zorder=3,
            )
        )
        self.ax.add_patch(
            FancyBboxPatch(
                (x, top - head),
                w,
                head,
                boxstyle="round,pad=0,rounding_size=0.5",
                fc="white" if planned else "#dde7f3",
                ec=INK,
                lw=1.0,
                ls=ls,
                zorder=3,
            )
        )
        if stereotype:
            self.text(x + w / 2, top - 1.2, f"«{stereotype}»", size=self.font - 1, color=MUTED)
        self.text(x + w / 2, top - head + 1.25, name, style="italic" if abstract else "normal")
        cy = top - head
        for group, italics in ((attrs, ()), (methods, abstract_methods)):
            if not group and not (group is attrs and methods):
                continue
            self.ax.plot([x, x + w], [cy, cy], color=INK, lw=0.8, zorder=4)
            if not group:
                cy -= 0.8
                continue
            cy -= pad
            for i, entry in enumerate(group):
                self.text(
                    x + 0.7,
                    cy - line / 2,
                    entry,
                    ha="left",
                    style="italic" if i in italics else "normal",
                )
                cy -= line
            cy -= pad
        for s in (name, *attrs, *methods):
            tw, _ = self.measure(s)
            if tw + 1.2 > w:
                print(f"  too wide: {s!r} needs {tw + 1.2:.1f} units, box is {w}")
        return x, y, w

    # -- connectors ------------------------------------------------------------------------
    def line(self, points, dashed=False):
        xs, ys = zip(*points, strict=False)
        self.ax.plot(
            xs, ys, color=INK, lw=0.9, ls=DASH if dashed else "-", zorder=2, solid_capstyle="butt"
        )

    def arrow(
        self,
        points,
        label=None,
        at=0,
        dx=0.0,
        dy=0.9,
        dashed=False,
        head="->",
        ha="center",
        size=None,
    ):
        """Polyline through ``points`` with an arrowhead at the end. ``head`` is a matplotlib
        arrow style: "->" (dependency), "-|>" (inheritance), "<->" or "-"."""
        ls = DASH if dashed else "-"
        if len(points) > 2:
            self.line(points[:-1], dashed)
        (x1, y1), (x2, y2) = points[-2], points[-1]
        if head == "-|>":
            props = dict(arrowstyle="-|>,head_length=0.9,head_width=0.45", fc="white", ec=INK)
        else:
            props = dict(
                arrowstyle=head + (",head_length=0.5,head_width=0.3" if head != "-" else ""),
                color=INK,
            )
        self.ax.annotate(
            "",
            xy=(x2, y2),
            xytext=(x1, y1),
            zorder=2,
            arrowprops=dict(**props, lw=0.9, ls=ls, shrinkA=0, shrinkB=0),
        )
        if label:
            (ax_, ay), (bx, by) = points[at], points[at + 1]
            self.text(
                (ax_ + bx) / 2 + dx,
                (ay + by) / 2 + dy,
                label,
                size=size or self.font - 1,
                color=MUTED,
                ha=ha,
            )

    def depends(self, start, end, label, side=1, t=0.5):
        """Dashed «include»/«extend» arrow from ``start`` to ``end``, its label written along the
        arrow on ``side`` (1 = left of the direction of travel, -1 = right), clear of the line."""
        self.arrow([start, end], dashed=True)
        (x1, y1), (x2, y2) = start, end
        ang = math.degrees(math.atan2(y2 - y1, x2 - x1))
        if ang > 90 or ang < -90:  # keep the text upright
            ang += 180
        length = math.hypot(x2 - x1, y2 - y1)
        nx, ny = -(y2 - y1) / length, (x2 - x1) / length
        off = 0.95
        mx, my = x1 + (x2 - x1) * t + nx * off * side, y1 + (y2 - y1) * t + ny * off * side
        tw, _ = self.measure(label, size=self.font - 1)
        if tw + 1.0 > length:
            print(f"  label {label!r} is longer than its arrow ({tw:.1f} vs {length:.1f})")
        self.text(
            mx, my, label, size=self.font - 1, color=MUTED, rotation=ang, rotation_mode="anchor"
        )

    def save(self, path):
        """Save cropped to what was drawn, so the canvas can be bigger than the figure."""
        from matplotlib.transforms import Bbox

        self.fig.canvas.draw()
        r = self.fig.canvas.get_renderer()
        boxes = [
            a.get_window_extent(r)
            for a in self.ax.get_children()
            if a.get_visible()
            and a is not self.ax.patch
            and type(a).__name__ not in ("Spine", "XAxis", "YAxis")
            and not (type(a).__name__ == "Text" and not a.get_text())
        ]
        box = Bbox.union(boxes).transformed(self.fig.dpi_scale_trans.inverted()).padded(0.04)
        self.width_in = box.width
        if box.width > 6.5 * self.font / 10.0 + 0.01:
            print(f"  {path}: {box.width:.2f} in wide, so text prints below 10 pt")
        self.fig.savefig(path, facecolor="white", bbox_inches=box)
        plt.close(self.fig)
