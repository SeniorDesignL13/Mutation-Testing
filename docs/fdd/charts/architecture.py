"""Component architecture (Figure 6) and deployment (Figure 19) diagrams, placed by hand.

Run from docs/fdd:  python charts/architecture.py
Writes diagrams/comp_arch.png and diagrams/deploy.png at their printed size (6.5 in wide).
Dashed outlines mark parts that are planned, not built.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from uml import Canvas

OUT = "diagrams/"


def components():
    c = Canvas(65, 79, font=10)

    # Interfaces
    c.package(1.5, 67.0, 62.0, 8.5, "Interfaces")
    c.component(11.5, 71.2, 18, 6, "Typer CLI\n(audit run, audit show)")
    c.component(32.0, 71.2, 16, 6, "Nuxt + PrimeVue\ndashboard (SD2)", planned=True)
    c.component(54.0, 71.2, 17, 6, "FastAPI service\n(results API in SD2)")

    # Core engine
    tab_end = c.package(1.5, 25.0, 41.0, 37.0, "Core engine")
    c.component(11.5, 56.0, 18, 6, "RAGTruth loader\nand sanity checks")
    c.component(32.0, 56.0, 17, 6, "Operator registry\n(spaCy, NLTK)")
    c.component(11.5, 45.0, 18, 6, "Mutation generator\nand validity filter")
    c.component(32.0, 43.0, 17, 7.5, "Statistics and\nresults (NumPy,\nSciPy, statsmodels)")
    c.component(
        11.5, 32.5, 18, 8, "Async judge runner\n(rate limit, retry,\ncache, fixtures,\nresume)"
    )

    # Stores
    c.database(49.0, 57.0, 11, 7, "PostgreSQL 16\n(SD2)", planned=True)
    c.database(54.0, 43.0, 16, 8, "Run directory\n(evaluations.jsonl,\nresults.json)")
    c.database(54.0, 31.0, 15, 6.5, "Response cache\n(SQLite)")

    # Adapters and the models they call
    c.package(1.5, 2.0, 41.0, 16.5, "Adapter layer")
    c.component(22.0, 14.0, 20, 5.5, "Judge interface\n+ contract tests")
    c.component(8.8, 5.6, 12.5, 5.5, "DeepEval\nfaithfulness")
    c.component(22.0, 5.6, 12.5, 5.5, "Ragas\nfaithfulness")
    c.component(35.2, 5.6, 12.5, 5.5, "Plain Python\ncallable")
    c.package(47.0, 2.0, 16.5, 16.5, "Judge backends")
    c.component(55.25, 13.0, 14.5, 5.0, "OpenAI API\n(optional)")
    c.component(55.25, 5.6, 14.5, 5.0, "Ollama\n(all audits)")

    # Connections
    # The CLI drives the whole engine, so its arrow ends on the package, clear of the tab.
    cli_x = max(tab_end + 2.0, 16.0)
    c.arrow([(cli_x, 68.2), (cli_x, 62.0)], "runs the audit", dx=1.0, dy=0, ha="left")
    c.arrow([(11.5, 53.0), (11.5, 48.0)], "records", dx=1.0, dy=0, ha="left")
    c.arrow([(26.5, 53.0), (19.0, 48.0)])
    c.arrow([(11.5, 42.0), (11.5, 36.5)], "mutants", dx=1.0, dy=0, ha="left")
    c.arrow([(20.5, 35.8), (48.5, 35.8), (48.5, 39.4)], "evaluations.jsonl", dx=1.5, dy=0.9)
    c.arrow([(20.5, 30.5), (46.5, 30.5)])
    c.arrow([(40.5, 43.0), (46.0, 43.0)], head="<->")
    c.arrow([(15.0, 28.5), (15.0, 16.75)])
    for x0, x1 in [(8.8, 16.0), (22.0, 22.0), (35.2, 28.0)]:
        c.arrow([(x0, 8.35), (x1, 11.25)], head="-|>")
    c.arrow([(42.5, 9.5), (47.0, 9.5)], "model\ncalls", dx=0, dy=-2.4)
    c.arrow([(40.0, 71.2), (45.5, 71.2)])
    c.arrow([(49.0, 68.2), (49.0, 60.4)])
    c.arrow([(60.0, 68.2), (60.0, 47.0)], "reads results", dx=-0.8, dy=-8.0, ha="right")
    c.save(OUT + "comp_arch.png")


def deployment():
    c = Canvas(65, 57, font=10)

    # The developer's machine, where everything runs today.
    c.node(1.5, 2.0, 33.0, 51.0, "Laptop or Senior Design lab PC")
    c.folder(10.0, 44.0, 13, 5, "runs/ and\nresponse cache")
    c.component(27.0, 44.0, 14, 6, "mtlj CLI\n(uv venv)")
    c.node(3.5, 4.0, 28.5, 31.0, "Docker Compose")
    c.component(11.0, 25.0, 12.5, 6, "frontend\nNuxt :3000")
    c.component(25.0, 25.0, 12.5, 6, "ollama :11434\n(profile: models)")
    c.component(11.0, 13.0, 12.5, 6, "api\nFastAPI :8000")
    c.database(25.0, 13.0, 11, 7.5, "db\nPostgres 16\n:5432")
    c.arrow([(20.0, 44.0), (16.5, 44.0)])
    c.arrow([(27.0, 41.0), (27.0, 28.0)])
    c.arrow([(11.0, 22.0), (11.0, 16.0)])
    c.arrow([(17.25, 13.0), (19.5, 13.0)])

    # GitHub: code, CI and dependency updates.
    c.service(38.0, 29.5, 25.5, 25.5, "GitHub")
    c.component(50.75, 49.0, 21, 5, "Dependabot")
    c.component(50.75, 41.5, 21, 5, "Repository\n+ branch protection")
    c.component(50.75, 34.0, 21, 5, "Actions CI (lint, tests,\nbuild; Compose Postgres)")
    c.arrow([(50.75, 46.5), (50.75, 44.0)])
    c.arrow([(50.75, 39.0), (50.75, 36.5)])

    # Where the dashboard is published in Senior Design II (option A in Section 17.2).
    c.node(38.0, 10.5, 24.3, 13.5, "GitHub Pages (SD2)", planned=True)
    c.component(50.15, 15.4, 20.0, 6.5, "Static dashboard\n+ bundled results.json", planned=True)
    c.arrow(
        [(50.75, 31.5), (50.75, 25.2)],
        "deploy on a\ntagged release",
        dx=-0.8,
        dy=-0.5,
        ha="right",
        dashed=True,
    )

    # The hosted judge model, called straight from the CLI.
    c.service(38.0, 1.5, 25.5, 6.0, "")
    c.text(50.75, 4.5, "OpenAI API (optional)", weight="bold")
    c.arrow([(34.0, 44.0), (36.6, 44.0), (36.6, 4.5), (38.0, 4.5)])
    c.save(OUT + "deploy.png")


if __name__ == "__main__":
    components()
    deployment()
