# Final Design Document (MTLJ-70, MTLJ-71)

The Senior Design I Final Design Document was submitted on December 1, 2026. The requirements
specification (MTLJ-71) is its Section 6.

| File | What it is |
|---|---|
| `L13_MTLJ_Final_Design_Document.pdf` | The submitted document, 114 pages |
| `final_design_document.md` | The same text as Markdown, exported from the team's Google Doc, with links to the figures below |
| `diagrams/`, `screenshots/` | Every figure in the document, as PNG |
| `charts/`, `diagrams/*.puml`, `data/` | The sources the figures are drawn from |

The team wrote and edited the document in Google Docs, which is where any later revision
should happen. The Markdown here is a snapshot for searching and reading on GitHub. Its tables
lose some formatting in the export, so cite the PDF.

## Regenerating figures

Each figure is drawn at its printed size, so its text prints at about 10 pt. Run these from
`docs/fdd`:

| Files | How |
|---|---|
| `diagrams/act_*.png`, `erd.png`, `seq_audit.png`, `state_run.png` | `java -jar plantuml.jar -tpng diagrams/*.puml` (PlantUML 1.2024.7, no Graphviz needed) |
| `diagrams/uc_overall.png`, `uc_audit.png`, `uc_review.png` | `python charts/use_cases.py` |
| `diagrams/comp_arch.png`, `deploy.png` | `python charts/architecture.py` |
| `diagrams/class_core.png`, `class_data.png` | `python charts/classes.py` |
| `diagrams/chart_*.png` | `python charts/make_charts.py data/ci_test_counts_2026-11-19.json` |
| `diagrams/mock_*.png` | Figma exports of the dashboard mockups (MTLJ-100) |
| `screenshots/jira_*.png` | Jira screenshots taken for the submission |

`charts/uml.py` is the shared drawing kit for the hand-placed diagrams. Its conventions keep the
figures consistent:

- A dashed outline marks something planned, labeled "(Sprint 5)" or "(SD2)".
- External services have a solid rounded frame.
- Lines attach to the nearest edge of a shape and never cross text.

To replace a figure in the Google Doc, push the new PNG and insert it from its
`raw.githubusercontent.com` URL at that commit. The Docs API only takes images from a public
URL.
