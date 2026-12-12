"""Auditing your own judge with ``--judge module:function`` (docs/adapters.md)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from typer.testing import CliRunner

from mtlj.cli.main import app
from mtlj.judges.base import RawScore

sys.path.insert(0, str(Path(__file__).parents[2]))  # Where `examples` is imported from.

from examples.keyword_judge import KeywordOverlapJudge, make_judge

RAGTRUTH_SAMPLE = Path(__file__).parent.parent / "data" / "ragtruth_sample.jsonl"
CONTEXT = {
    "passages": [{"passage_id": "p1", "text": "Paris is the capital of France.", "title": None}]
}

runner = CliRunner(env={"COLUMNS": "200"})


def audit(tmp_path: Path, judge: str, *extra: str):
    return runner.invoke(
        app,
        [
            "audit",
            "run",
            "--dataset",
            str(RAGTRUTH_SAMPLE),
            "--judge",
            judge,
            "--limit",
            "2",
            "--samples",
            "2",
            "--output",
            str(tmp_path / "run"),
            *extra,
        ],
    )


# --------------------------------------------------
# the example judge
# --------------------------------------------------


def test_the_example_judge_scores_supported_sentences():
    judge = make_judge(None)
    assert isinstance(judge, KeywordOverlapJudge)
    assert judge("Q?", "Paris is the capital of France.", CONTEXT).score == 1.0
    swapped = judge("Q?", "Lyon is the capital of France. Paris is in France.", CONTEXT)
    assert swapped.score == 0.5
    assert (swapped.verdict_counts.yes, swapped.verdict_counts.no, swapped.n_claims) == (1, 1, 2)


def test_the_example_judge_raises_when_it_cant_score():
    with pytest.raises(ValueError, match="no sentences"):
        KeywordOverlapJudge().score_raw("Q?", "  ", CONTEXT)


def test_the_example_judge_audits_end_to_end(tmp_path: Path):
    result = audit(tmp_path, "examples.keyword_judge:make_judge")

    assert result.exit_code == 0, result.output
    assert "Judge: keyword-overlap (none, version 1.0.0)" in result.output
    results = json.loads((tmp_path / "run" / "results.json").read_text(encoding="utf-8"))
    assert results["run"]["judge"]["name"] == "keyword-overlap"
    # The saved settings name the judge the same way, so a rerun or resume finds it.
    assert 'judge = "examples.keyword_judge:make_judge"' in (
        tmp_path / "run" / "config.toml"
    ).read_text(encoding="utf-8")


# --------------------------------------------------
# loading a judge from a module
# --------------------------------------------------


def write_module(directory: Path, name: str, body: str) -> None:
    (directory / f"{name}.py").write_text(body, encoding="utf-8")


def test_a_judge_module_is_imported_from_the_current_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    write_module(
        tmp_path,
        "my_cwd_judge",
        "from mtlj.judges.callable import CallableJudge\n"
        "def build(model):\n"
        "    return CallableJudge(lambda *_: 0.5, name='mine', model=model or 'default-m')\n",
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "path", list(sys.path))  # Undo the import path change afterwards.
    result = audit(tmp_path, "my_cwd_judge:build", "--model", "m2")

    assert result.exit_code == 0, result.output
    assert "Judge: mine (m2, version 1.0.0)" in result.output


@pytest.mark.parametrize(
    ("spec", "body", "message"),
    [
        ("no_such_module_xyz:make", None, "can't import 'no_such_module_xyz'"),
        ("bad_judge_a:missing", "x = 1\n", "has no 'missing'"),
        ("bad_judge_b:x", "x = 1\n", "isn't callable"),
        (
            "bad_judge_c:make",
            "def make(model):\n    return 'not a judge'\n",
            "returned 'not a judge'",
        ),
        ("bad_judge_d:make", "def make(model):\n    raise RuntimeError('no key')\n", "no key"),
        (":make", None, "write it as module:function"),
        ("bad_judge_e:", None, "write it as module:function"),
    ],
)
def test_a_judge_that_cant_be_loaded_stops_the_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, spec: str, body: str | None, message: str
):
    if body is not None:
        write_module(tmp_path, spec.split(":")[0], body)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "path", list(sys.path))
    result = audit(tmp_path, spec)

    assert result.exit_code == 2
    assert message in result.output
    assert not (tmp_path / "run").exists()


def test_an_unknown_judge_name_mentions_custom_judges(tmp_path: Path):
    result = audit(tmp_path, "no-such-judge")
    assert result.exit_code == 2
    assert "module:function" in result.output


def test_a_raw_score_type_is_importable_for_adapters():
    # docs/adapters.md imports these from mtlj.judges.base.
    assert RawScore(1.0).score == 1.0
