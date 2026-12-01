"""Use case diagrams (Figures 3, 4 and 5), drawn by hand so the lines stay straight and readable.

Run from docs/fdd:  python charts/use_cases.py
Writes diagrams/uc_overall.png, diagrams/uc_audit.png and diagrams/uc_review.png.

Each figure is drawn at the size it is printed (6.5 in wide), so every font size below is the size
on the page. One data unit is 0.1 inch. Colors and font match diagrams/_style.iuml, so these sit
next to the PlantUML diagrams without looking different.
"""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Ellipse, FancyBboxPatch

INK = "#33415c"
TITLE = "#1f2a44"
FILL = "#eef3fa"
MUTED = "#5b6270"
FONT = 10.5
OUT = "diagrams/"
plt.rcParams.update({"font.family": "Arial"})


class Canvas:
    def __init__(self, width_units, height_units):
        self.fig = plt.figure(figsize=(width_units / 10, height_units / 10), dpi=300)
        self.ax = self.fig.add_axes([0, 0, 1, 1])
        self.ax.set_xlim(0, width_units)
        self.ax.set_ylim(0, height_units)
        self.ax.axis("off")

    def system(self, x, y, w, h, title):
        """System boundary with its name in the bottom-right corner."""
        self.ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1",
                                         fc="#f8fafc", ec="#8a94a6", lw=1.1))
        self.ax.text(x + w - 1, y + 1.2, title, fontsize=FONT + 1, weight="bold", color=TITLE,
                     ha="right")

    def actor(self, x, y, label, side="below"):
        """Stick figure: head at (x, y + 2.2), feet at y - 2. Lines attach at (x +- 1.1, y + 0.9)."""
        kw = dict(color=INK, lw=1.1)
        self.ax.add_patch(plt.Circle((x, y + 2.2), 0.65, fc="white", ec=INK, lw=1.1, zorder=4))
        self.ax.plot([x, x], [y + 1.55, y - 0.6], **kw)
        self.ax.plot([x - 1.1, x + 1.1], [y + 0.9, y + 0.9], **kw)
        self.ax.plot([x, x - 0.9], [y - 0.6, y - 2.0], **kw)
        self.ax.plot([x, x + 0.9], [y - 0.6, y - 2.0], **kw)
        box = dict(fc="white", ec="none", pad=0.5)
        if side == "below":
            self.ax.text(x, y - 2.5, label, ha="center", va="top", fontsize=FONT, color=TITLE,
                         zorder=5, bbox=box)
        else:
            self.ax.text(x + 1.8, y + 0.4, label, ha="left", va="center", fontsize=FONT,
                         color=TITLE, zorder=5, bbox=box)

    def uc(self, x, y, label, planned=False, w=19.0, h=5.0):
        self.ax.add_patch(Ellipse((x, y), w, h, fc="white" if planned else FILL, ec=INK, lw=1.0,
                                  ls=(0, (4, 2.5)) if planned else "-", zorder=2))
        self.ax.text(x, y, label, ha="center", va="center", fontsize=FONT, color=TITLE,
                     linespacing=1.1, zorder=3)

    def line(self, x1, y1, x2, y2):
        self.ax.plot([x1, x2], [y1, y2], color=INK, lw=0.9, zorder=1)

    def dep(self, x1, y1, x2, y2, label, lx, ly, ha="center"):
        """Dashed dependency arrow (include or extend) from (x1, y1) to (x2, y2)."""
        self.ax.annotate("", xy=(x2, y2), xytext=(x1, y1), zorder=1,
                         arrowprops=dict(arrowstyle="->", ls=(0, (4, 2.5)), color=INK, lw=0.9))
        self.ax.text(lx, ly, label, fontsize=FONT - 1, color=MUTED, ha=ha, va="center", zorder=3)

    def note(self, x, y, text):
        self.ax.text(x, y, text, ha="center", va="center", fontsize=FONT - 1, color=MUTED,
                     style="italic")

    def save(self, name):
        self.fig.savefig(OUT + name, facecolor="white", bbox_inches="tight", pad_inches=0.04)
        plt.close(self.fig)


W, H = 19.0, 5.0  # default oval size


def overall():
    """Figure 3: every use case, with what works today and what is planned."""
    c = Canvas(65, 57)
    c.system(9.6, 3.6, 46.2, 44.6, "MTLJ judge audit system")
    L, R = 20.0, 44.5
    rows = [43.5, 37.5, 31.5, 25.5, 19.5, 13.5, 7.5]
    left = [
        ("Run an audit", False),
        ("Resume an\ninterrupted audit", True),
        ("Read rates with\nintervals", False),
        ("Wrap a judge\nin an adapter", False),
        ("View a judge profile\n(dashboard)", True),
        ("Compare two judges\nor two versions", True),
        ("Inspect a missed\nmutant", True),
    ]
    for y, (label, planned) in zip(rows, left):
        c.uc(L, y, label, planned)
    c.uc(R, rows[0], "Gate a prompt change\non audit results", planned=True)
    c.uc(R, rows[2], "Configure an audit\n(dataset, judge,\nbattery, N)", h=6.2)
    c.uc(R, rows[5], "Review a sample\nof mutants", planned=True)

    c.actor(4.0, 25.5, "ML / LLM\nengineer")
    for y in rows:
        c.line(5.1, 26.4, L - W / 2, y)
    c.actor(60.0, rows[0] - 0.6, "CI pipeline")
    c.line(58.9, rows[0] + 0.3, R + W / 2, rows[0])
    c.actor(60.0, rows[5] - 0.6, "Team\nannotator")
    c.line(58.9, rows[5] + 0.3, R + W / 2, rows[5])
    c.actor(L, 51.8, "Judge backend (hosted API or Ollama)", side="right")
    c.line(L, 49.8, L, rows[0] + H / 2)  # running an audit calls the judge

    c.dep(R - W / 2, rows[0], L + W / 2, rows[0], "«include»", (L + R) / 2, rows[0] + 2.1)
    c.dep(L + 5.5, rows[0] - H / 2 + 0.2, R - 6.0, rows[2] + 3.0, "«include»",
          (L + R) / 2 + 1.5, (rows[0] + rows[2]) / 2 + 0.4, ha="left")
    c.note(32.5, 1.6, "Solid ovals work today from the command line. Dashed ovals are planned: "
           "resume in the\nwinter break sprint, the rest in Senior Design II.")
    c.save("uc_overall.png")


def audit():
    """Figure 4: the parts of running an audit."""
    c = Canvas(65, 63)
    c.system(10.0, 6.0, 46.5, 55.0, "Run an audit (detail)")
    L, R = 21.0, 45.0
    a = [56.5, 50.0, 43.5, 37.0, 30.5, 18.0]  # left column
    c.uc(L, a[0], "Choose dataset\n(gold, corpus-v1, file)")
    c.uc(L, a[1], "Choose operator battery\nand intensities")
    c.uc(L, a[2], "Set samples, seed,\nconcurrency")
    c.uc(L, a[3], "Confirm a large run\n(over 1,000 scorings)")
    c.uc(L, a[4], "Print summary\n(audit show)")
    c.uc(L, a[5], "Score originals and\nmutants N times")
    b = {"validate": 50.0, "generate": 37.0, "write": 29.0, "cache": 18.0, "retry": 11.5}
    c.uc(R, b["validate"], "Validate settings\nbefore any call")
    c.uc(R, b["generate"], "Generate mutants\nwith provenance")
    c.uc(R, b["write"], "Write run directory\nand results.json")
    c.uc(R, b["cache"], "Answer from response\ncache or fixtures", w=20)
    c.uc(R, b["retry"], "Retry transient\nfailures")

    c.actor(4.0, 37.0, "ML / LLM\nengineer")
    for y in a:
        c.line(5.1, 37.9, L - W / 2, y)
    c.actor(L, 2.4, "Judge backend (hosted API or Ollama)", side="right")
    c.line(L, 5.25, L, a[5] - H / 2)

    # Every setting includes validation (one label for the three arrows).
    for y in a[:3]:
        dy = (y - b["validate"]) * 0.18
        c.dep(L + W / 2 - 0.4, y - dy, R - W / 2 + 0.2, b["validate"] + dy * 0.6, "", 0, 0)
    c.ax.text(33.0, 55.3, "«include»", fontsize=FONT - 1, color=MUTED, ha="center", va="center")
    # Scoring includes generating the mutants and writing the run directory ...
    c.dep(L + 6.0, a[5] + 2.0, R - 7.5, b["generate"] - 2.1, "", 0, 0)
    c.dep(L + 8.5, a[5] + 1.3, R - W / 2 + 0.6, b["write"] - 0.9, "", 0, 0)
    c.ax.text(36.0, 24.6, "«include»", fontsize=FONT - 1, color=MUTED, ha="left", va="center")
    # ... and is extended by stored scores and by retries.
    c.dep(R - 10.0, b["cache"], L + W / 2, a[5], "", 0, 0)
    c.dep(R - W / 2 + 0.5, b["retry"] + 0.9, L + W / 2 - 1.5, a[5] - 1.6, "", 0, 0)
    c.ax.text(34.2, 15.9, "«extend»", fontsize=FONT - 1, color=MUTED, ha="center", va="center")
    c.save("uc_audit.png")


def review():
    """Figure 5: the dashboard and the validation study (Senior Design II)."""
    c = Canvas(65, 60)
    L, R = 24.0, 46.5
    # Validation study, top.
    c.system(13.0, 31.5, 44.0, 26.5, "Validation study (SD2)")
    v = [53.0, 46.0, 39.0]
    c.uc(L, v[0], "Draw a stratified\nsample (100+ edits)", planned=True)
    c.uc(L, v[1], "Compute agreement\n(kappa or alpha)", planned=True)
    c.uc(L, v[2], "Fix or drop weak\noperators", planned=True)
    c.uc(R, v[0], "Label whether the\nexpected direction holds", planned=True, w=21)
    c.actor(5.0, 45.4, "Product\nOwner")
    for y in v:
        c.line(6.1, 46.3, L - W / 2, y)
    c.actor(61.0, v[0] - 0.6, "Team\nannotator")
    c.line(59.9, v[0] + 0.3, R + 21 / 2, v[0])
    # Dashboard, bottom.
    c.system(13.0, 1.0, 44.0, 27.5, "Dashboard (SD2)")
    d = [24.0, 17.5, 11.0, 4.5]
    c.uc(L, d[0], "Open a run's\njudge profile", planned=True)
    c.uc(L, d[1], "Compare two runs", planned=True)
    c.uc(L, d[2], "View dose-response\ncurves", planned=True)
    c.uc(L, d[3], "Download results.json", planned=True)
    c.uc(R, d[1], "Open the mutant\nexplorer", planned=True)
    c.dep(R - W / 2 + 0.6, d[1] + 1.0, L + W / 2 - 1.2, d[0] - 1.6, "«extend»", 37.5, 22.6)
    c.actor(5.0, 14.4, "ML / LLM\nengineer")
    for y in d:
        c.line(6.1, 15.3, L - W / 2, y)
    c.save("uc_review.png")


if __name__ == "__main__":
    overall()
    audit()
    review()
