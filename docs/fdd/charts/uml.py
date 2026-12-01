"""Small drawing kit for the hand-placed UML figures (architecture and deployment).

Figures are drawn at the size they are printed, so font sizes are the sizes on the page. One data
unit is 0.1 inch. Colors and font match diagrams/_style.iuml.
"""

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
FONT = 10.0
plt.rcParams.update({"font.family": "Arial"})


class Canvas:
    def __init__(self, width_units, height_units):
        self.fig = plt.figure(figsize=(width_units / 10, height_units / 10), dpi=300)
        self.ax = self.fig.add_axes([0, 0, 1, 1])
        self.ax.set_xlim(0, width_units)
        self.ax.set_ylim(0, height_units)
        self.ax.axis("off")

    def text(self, x, y, s, size=FONT, **kw):
        kw.setdefault("color", TITLE)
        kw.setdefault("ha", "center")
        kw.setdefault("va", "center")
        self.ax.text(x, y, s, fontsize=size, linespacing=1.15, zorder=6, **kw)

    # -- containers ------------------------------------------------------------------------
    def package(self, x, y, w, h, title, dashed=False):
        """Package frame (x, y is the bottom-left corner) with a tab holding its name."""
        tab_w = len(title) * 0.62 + 2.0
        ls = (0, (4, 2.5)) if dashed else "-"
        self.ax.add_patch(Rectangle((x, y), w, h, fc="none", ec=FRAME, lw=1.1, ls=ls, zorder=1))
        self.ax.add_patch(Polygon([(x, y + h), (x, y + h + 2.2), (x + tab_w, y + h + 2.2),
                                   (x + tab_w + 1.0, y + h)], closed=True, fc="white", ec=FRAME,
                                  lw=1.1, ls=ls, zorder=1))
        self.text(x + 0.8, y + h + 1.1, title, weight="bold", ha="left")

    def node(self, x, y, w, h, title, depth=1.2):
        """UML node (a 3D box) with its name at the top."""
        self.ax.add_patch(Polygon([(x, y + h), (x + depth, y + h + depth),
                                   (x + w + depth, y + h + depth), (x + w, y + h)],
                                  closed=True, fc="white", ec=FRAME, lw=1.1, zorder=1))
        self.ax.add_patch(Polygon([(x + w, y), (x + w + depth, y + depth),
                                   (x + w + depth, y + h + depth), (x + w, y + h)],
                                  closed=True, fc="white", ec=FRAME, lw=1.1, zorder=1))
        self.ax.add_patch(Rectangle((x, y), w, h, fc="white", ec=FRAME, lw=1.1, zorder=1))
        self.text(x + w / 2, y + h - 1.4, title, weight="bold")

    def cloud(self, x, y, w, h, title):
        """External service boundary: rounded, dashed, with its name at the top."""
        self.ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=2.0",
                                         fc="white", ec=FRAME, lw=1.1, ls=(0, (4, 2.5)),
                                         zorder=1))
        self.text(x + w / 2, y + h - 1.4, title, weight="bold")

    # -- elements --------------------------------------------------------------------------
    def component(self, cx, cy, w, h, label, planned=False):
        """UML component box centred on (cx, cy), with the component icon top right."""
        x, y = cx - w / 2, cy - h / 2
        self.ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.6",
                                         fc="white" if planned else FILL, ec=INK, lw=1.0,
                                         ls=(0, (4, 2.5)) if planned else "-", zorder=3))
        ix, iy = x + w - 2.3, y + h - 1.5
        self.ax.add_patch(Rectangle((ix, iy), 1.5, 1.0, fc="white", ec=INK, lw=0.7, zorder=4))
        for dy in (0.18, 0.58):
            self.ax.add_patch(Rectangle((ix - 0.3, iy + dy), 0.6, 0.25, fc="white", ec=INK,
                                        lw=0.7, zorder=4))
        self.text(cx, cy - (0.3 if h > 5 else 0), label)
        return x, y, w, h

    def database(self, cx, cy, w, h, label, planned=False):
        """Cylinder centred on (cx, cy)."""
        x, y, rim = cx - w / 2, cy - h / 2, 1.2
        fc = "white" if planned else STORE
        ls = (0, (4, 2.5)) if planned else "-"
        self.ax.add_patch(Rectangle((x, y + rim / 2), w, h - rim, fc=fc, ec="none", zorder=3))
        self.ax.plot([x, x], [y + rim / 2, y + h - rim / 2], color=INK, lw=1.0, ls=ls, zorder=3)
        self.ax.plot([x + w, x + w], [y + rim / 2, y + h - rim / 2], color=INK, lw=1.0, ls=ls,
                     zorder=3)
        self.ax.add_patch(Ellipse((cx, y + rim / 2), w, rim, fc=fc, ec=INK, lw=1.0, ls=ls,
                                  zorder=2))
        self.ax.add_patch(Ellipse((cx, y + h - rim / 2), w, rim, fc=fc, ec=INK, lw=1.0, ls=ls,
                                  zorder=4))
        self.text(cx, cy - rim / 3, label)

    def folder(self, cx, cy, w, h, label):
        x, y = cx - w / 2, cy - h / 2
        self.ax.add_patch(Polygon([(x, y), (x, y + h + 1.0), (x + w * 0.35, y + h + 1.0),
                                   (x + w * 0.42, y + h), (x + w, y + h), (x + w, y)],
                                  closed=True, fc=STORE, ec=INK, lw=1.0, zorder=3))
        self.text(cx, cy, label)

    def class_box(self, x, top, w, name, attrs=(), methods=(), abstract=False, stereotype=None,
                  planned=False, abstract_methods=()):
        """UML class with name, attribute and method compartments; (x, top) is its top-left.
        Returns (x, bottom, w). Abstract names and methods are in italics, as in UML."""
        line, pad = 1.6, 0.55
        head = 2.6 + (1.5 if stereotype else 0)
        h = head
        if attrs or methods:
            h += (len(attrs) * line + 2 * pad) if attrs else 0.8
            h += (len(methods) * line + 2 * pad) if methods else 0
        y = top - h
        ls = (0, (4, 2.5)) if planned else "-"
        self.ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.5",
                                         fc="white" if planned else "#f7f9fc", ec=INK, lw=1.0,
                                         ls=ls, zorder=3))
        self.ax.add_patch(FancyBboxPatch((x, top - head), w, head,
                                         boxstyle="round,pad=0,rounding_size=0.5",
                                         fc="white" if planned else "#dde7f3", ec=INK, lw=1.0,
                                         ls=ls, zorder=3))
        if stereotype:
            self.text(x + w / 2, top - 1.2, f"«{stereotype}»", size=FONT - 1, color=MUTED)
        self.text(x + w / 2, top - head + 1.25, name,
                  style="italic" if abstract else "normal")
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
                self.text(x + 0.7, cy - line / 2, entry, ha="left",
                          style="italic" if i in italics else "normal")
                cy -= line
            cy -= pad
        self.width_check(name, attrs, methods, w)
        return x, y, w

    def width_check(self, name, attrs, methods, w):
        """Warn when a line of text is wider than its class box."""
        r = self.fig.canvas.get_renderer()
        for s in (name, *attrs, *methods):
            t = self.ax.text(0, 0, s, fontsize=FONT)
            width = t.get_window_extent(r).width / self.fig.dpi * 10
            t.remove()
            if width + 1.2 > w:
                print(f"  too wide: {s!r} needs {width + 1.2:.1f} units, box is {w}")

    # -- connectors ------------------------------------------------------------------------
    def arrow(self, points, label=None, at=0, dx=0.0, dy=0.9, dashed=False, head="->",
              ha="center", size=FONT - 1):
        """Polyline through ``points`` with an arrowhead at the end. ``head`` is a matplotlib
        arrow style: "->" (dependency), "-|>" (realization when dashed), "<->" or "-"."""
        ls = (0, (4, 2.5)) if dashed else "-"
        for (x1, y1), (x2, y2) in zip(points[:-2], points[1:-1]):
            self.ax.plot([x1, x2], [y1, y2], color=INK, lw=0.9, ls=ls, zorder=2,
                         solid_capstyle="butt")
        (x1, y1), (x2, y2) = points[-2], points[-1]
        style = head
        if head == "-|>":
            props = dict(arrowstyle="-|>,head_length=0.9,head_width=0.45", fc="white", ec=INK)
        else:
            props = dict(arrowstyle=style + (",head_length=0.5,head_width=0.3"
                                             if style != "-" else ""), color=INK)
        self.ax.annotate("", xy=(x2, y2), xytext=(x1, y1), zorder=2,
                         arrowprops=dict(**props, lw=0.9, ls=ls, shrinkA=0, shrinkB=0))
        if label:
            (ax_, ay), (bx, by) = points[at], points[at + 1]
            self.text((ax_ + bx) / 2 + dx, (ay + by) / 2 + dy, label, size=size, color=MUTED,
                      ha=ha)

    def save(self, path):
        self.fig.savefig(path, facecolor="white", bbox_inches="tight", pad_inches=0.04)
        plt.close(self.fig)
