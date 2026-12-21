"""scripts/pilot_analysis.py replays the recorded pilot, whatever today's operators make."""

from __future__ import annotations

import importlib.util
import json
from collections import Counter
from pathlib import Path

import pytest

import mtlj.engine.generator

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def pilot():
    spec = importlib.util.spec_from_file_location(
        "pilot_analysis", ROOT / "scripts" / "pilot_analysis.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_recorded_generation_matches_the_published_pilot(pilot, monkeypatch) -> None:
    def refuse(*args, **kwargs):
        raise AssertionError("the replay must not depend on today's battery or operators")

    monkeypatch.setattr(mtlj.engine.generator, "default_battery", refuse)
    monkeypatch.setattr(mtlj.engine.generator, "generate_mutants", refuse)

    generation = pilot.recorded_generation()

    published = json.loads((ROOT / "docs" / "pilot" / "summary.json").read_text(encoding="utf-8"))
    assert len(generation.originals) == published["saturation"]["originals"]
    assert len(generation.mutants) == published["saturation"]["mutants"]
    skips = Counter(f"{s.operator_name}:{s.reason}" for s in generation.skipped)
    assert skips == published["skips"]
