"""Fixtures for every CLI test."""

from pathlib import Path

import pytest

from mtlj.cli import main as cli


@pytest.fixture(autouse=True)
def response_cache_in_tmp(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Each test's default response cache, kept out of the repository's runs/ folder.

    Without this, ``audit run`` would cache stub judges' scores in runs/, and a later test (or
    test run) would get them back instead of calling its own stub.
    """
    path = tmp_path / "cache" / "response-cache.sqlite"
    monkeypatch.setattr(cli, "DEFAULT_CACHE_FILE", path)
    return path
