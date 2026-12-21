# spaCy models

spaCy's models aren't on PyPI. They're published as wheels on
[spaCy's GitHub releases](https://github.com/explosion/spacy-models/releases), and the ones mtlj
uses are kept here, unchanged, so `uv sync` installs them from the repo.

| Wheel | From | SHA-256 | License |
|---|---|---|---|
| `en_core_web_sm-3.8.0-py3-none-any.whl` | [en_core_web_sm-3.8.0](https://github.com/explosion/spacy-models/releases/tag/en_core_web_sm-3.8.0) | `1932429db727d4bff3deed6b34cfc05df17794f4a52eeb26cf8928f7c1a0fb85` | MIT (its `LICENSE` is inside the wheel) |

**Why not the release URL?** `pyproject.toml` used to point uv at the release download. Since
late October 2026 that has failed every Dependabot Python update, security updates included:
Dependabot sends its GitHub credentials with uv's request for the file, and GitHub refuses it
([dependabot-core #16790](https://github.com/dependabot/dependabot-core/issues/16790)). Dependabot
reads wheels stored in the repo, so keeping the file here avoids the problem. It can go back to
the URL once that issue is fixed.

**Adding or upgrading a model.** Download the wheel from its release page into this folder, add
or change its line under `[tool.uv.sources]` in `pyproject.toml`
(`{ path = "vendor/spacy-models/<file>.whl" }`), run `uv lock`, and add it to the table above
with its SHA-256 (`sha256sum <file>.whl`). Delete a wheel nothing uses any more. A model's
version must match spaCy's minor version (3.8.x models for spaCy 3.8).
