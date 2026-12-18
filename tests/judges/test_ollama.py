"""Serving the faithfulness judges' models with Ollama, against a fake server (no network)."""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest
from typer.testing import CliRunner

from mtlj.cli.main import app
from mtlj.engine.cache import CachedScore, CacheKeys, ResponseCache, judge_identity
from mtlj.judges import ollama
from mtlj.judges.deepeval import faithfulness as deepeval_faithfulness
from mtlj.judges.deepeval.faithfulness import DeepEvalFaithfulnessJudge
from mtlj.judges.ollama import OllamaError, OllamaModelInfo, fetch_model_info, model_name
from mtlj.judges.ragas import faithfulness as ragas_faithfulness
from mtlj.judges.ragas.faithfulness import RagasFaithfulnessJudge

DIGEST = "sha256:" + "a" * 64
TAGS = {
    "models": [
        {
            "name": "qwen2.5:7b-instruct",
            "model": "qwen2.5:7b-instruct",
            "digest": DIGEST,
            "details": {
                "family": "qwen2",
                "parameter_size": "7.6B",
                "quantization_level": "Q4_K_M",
            },
        },
        {"name": "llama3.2:latest", "model": "llama3.2:latest", "digest": "sha256:b"},
    ]
}
INFO = OllamaModelInfo(
    name="qwen2.5:7b-instruct",
    digest=DIGEST,
    quantization="Q4_K_M",
    parameter_size="7.6B",
    family="qwen2",
    context_length=8192,
)


def server(
    payload: Any = TAGS,
    status: int = 200,
    *,
    context_length: int | None = 8192,
    load_status: int = 200,
    requests: list[str] | None = None,
) -> httpx.MockTransport:
    """A fake Ollama: /api/tags answers ``payload``, loading a model answers ``load_status``, and
    /api/ps lists the loaded model with ``context_length`` (left out when None, as an older
    Ollama does)."""
    loaded: list[str] = []

    def handle(request: httpx.Request) -> httpx.Response:
        if requests is not None:
            requests.append(f"{request.method} {request.url.path}")
        if request.url.path == "/api/tags":
            return httpx.Response(status, json=payload)
        if request.url.path == "/api/generate":
            body = json.loads(request.content)
            # Only a load: no prompt, and nothing that changes the server's defaults.
            assert set(body) == {"model"}
            if load_status != 200:
                return httpx.Response(load_status, json={"error": "out of memory"})
            loaded.append(body["model"])
            return httpx.Response(200, json={"model": body["model"], "done": True})
        assert request.url.path == "/api/ps"
        models = []
        for name in loaded:
            entry: dict[str, Any] = {"name": name, "model": name, "digest": DIGEST}
            if context_length is not None:
                entry["context_length"] = context_length
            models.append(entry)
        return httpx.Response(200, json={"models": models})

    return httpx.MockTransport(handle)


def no_score(*_: object) -> float:
    raise AssertionError("not called")


# --------------------------------------------------
# model names and the server address
# --------------------------------------------------


def test_only_prefixed_models_are_ollama_models():
    assert model_name("ollama/qwen2.5:7b-instruct") == "qwen2.5:7b-instruct"
    assert model_name("gpt-4o-mini") is None
    with pytest.raises(OllamaError, match="names no Ollama model"):
        model_name("ollama/ ")


def test_server_address_comes_from_the_environment(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("OLLAMA_BASE_URL", raising=False)
    assert ollama.base_url() == "http://localhost:11434"
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://ollama:11434/")
    assert ollama.base_url() == "http://ollama:11434"


# --------------------------------------------------
# fetch_model_info
# --------------------------------------------------


def test_model_info_records_the_exact_weights_and_context():
    requests: list[str] = []
    info = fetch_model_info(
        "qwen2.5:7b-instruct", url="http://x", transport=server(requests=requests)
    )
    assert info == INFO
    assert info.serving() == {
        "backend": "ollama",
        "model": "qwen2.5:7b-instruct",
        "digest": DIGEST,
        "quantization": "Q4_K_M",
        "parameter_size": "7.6B",
        "context_length": 8192,
    }
    # The model is loaded before /api/ps is asked, so the context is the one it's served with.
    assert requests == ["GET /api/tags", "POST /api/generate", "GET /api/ps"]


def test_an_ollama_without_a_context_length_warns(caplog: pytest.LogCaptureFixture):
    with caplog.at_level("WARNING", logger="mtlj.judges.ollama"):
        info = fetch_model_info(
            "qwen2.5:7b-instruct", url="http://x", transport=server(context_length=None)
        )
    assert info.context_length is None
    assert info.serving()["context_length"] is None
    assert "--refresh-cache" in caplog.text


def test_a_model_that_wont_load_says_so():
    with pytest.raises(OllamaError, match=r"couldn't load 'qwen2\.5:7b-instruct'.*out of memory"):
        fetch_model_info("qwen2.5:7b-instruct", url="http://x", transport=server(load_status=500))


def test_a_name_without_a_tag_means_latest():
    info = fetch_model_info("llama3.2", url="http://x", transport=server())
    assert (info.name, info.digest) == ("llama3.2:latest", "sha256:b")
    # Details Ollama didn't list are recorded as unknown, not guessed.
    assert (info.quantization, info.parameter_size) == (None, None)


def test_a_model_that_isnt_pulled_says_how_to_pull_it():
    with pytest.raises(OllamaError, match="ollama pull mistral"):
        fetch_model_info("mistral", url="http://x", transport=server())


def test_a_server_that_isnt_running_says_how_to_start_it():
    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    with pytest.raises(OllamaError, match="can't reach Ollama at http://x"):
        fetch_model_info("qwen2.5", url="http://x", transport=httpx.MockTransport(refuse))


@pytest.mark.parametrize(
    ("payload", "status", "message"),
    [
        ({"error": "boom"}, 500, "can't reach Ollama"),
        ({"nothing": []}, 200, "didn't answer like an Ollama server"),
        ({"models": [{"name": "qwen2.5:latest"}]}, 200, "without a digest"),
    ],
)
def test_odd_answers_are_refused(payload: Any, status: int, message: str):
    with pytest.raises(OllamaError, match=message):
        fetch_model_info("qwen2.5", url="http://x", transport=server(payload, status))


# --------------------------------------------------
# the judges
# --------------------------------------------------


@pytest.mark.parametrize(
    "make",
    [
        lambda **kw: DeepEvalFaithfulnessJudge(measure=no_score, **kw),
        lambda **kw: RagasFaithfulnessJudge(measure=no_score, **kw),
    ],
    ids=["deepeval", "ragas"],
)
def test_an_ollama_judge_records_and_caches_on_its_weights(make):
    judge = make(model="ollama/qwen2.5:7b-instruct", ollama_info=INFO)

    assert judge.model == "ollama/qwen2.5:7b-instruct"
    assert judge.serving == INFO.serving()
    assert judge.cache_settings()["serving"] == INFO.serving()
    # A local model is free: one call at a time on the GPU, and no API rate limit.
    assert (judge.default_max_concurrency, judge.default_rate_limit) == (1, None)
    # The weights are part of the cache key, so another quantization never reuses its scores.
    requantized = make(
        model="ollama/qwen2.5:7b-instruct",
        ollama_info=OllamaModelInfo(INFO.name, "sha256:c", "Q8_0", "7.6B", "qwen2"),
    )
    assert judge_identity(judge) != judge_identity(requantized)
    # So is the context length: a shorter one can cut passages off and change the score.
    shorter = make(
        model="ollama/qwen2.5:7b-instruct",
        ollama_info=OllamaModelInfo(
            INFO.name, INFO.digest, INFO.quantization, INFO.parameter_size, INFO.family, 2048
        ),
    )
    assert judge_identity(judge) != judge_identity(shorter)
    # The server address isn't, so the same weights on another machine share a cache.
    assert "localhost" not in json.dumps(judge_identity(judge))


@pytest.mark.parametrize(
    "make",
    [
        lambda info: DeepEvalFaithfulnessJudge(
            "ollama/qwen2.5:7b-instruct", measure=no_score, ollama_info=info
        ),
        lambda info: RagasFaithfulnessJudge(
            "ollama/qwen2.5:7b-instruct", measure=no_score, ollama_info=info
        ),
    ],
    ids=["deepeval", "ragas"],
)
def test_a_new_context_length_misses_the_cache(make, tmp_path):
    """MTLJ-117: the same weights at another context length never get the old scores."""
    at_8k = make(INFO)
    at_2k = make(
        OllamaModelInfo(
            INFO.name, INFO.digest, INFO.quantization, INFO.parameter_size, INFO.family, 2048
        )
    )
    context = {"passages": [{"text": "Paris is the capital of France."}]}
    call = ("Capital of France?", "Paris.", context, 0)
    score = CachedScore(score=0.9, raw_score=0.9, latency_ms=12.0)
    with ResponseCache(tmp_path / "cache.sqlite") as cache:
        cache.put(CacheKeys(at_8k)(*call), at_8k, score)
        assert cache.get(CacheKeys(at_8k)(*call)) == score
        assert cache.get(CacheKeys(at_2k)(*call)) is None
        # And the same context length again is still a hit.
        assert cache.get(CacheKeys(make(INFO))(*call)) == score


@pytest.mark.parametrize(
    "make",
    [
        lambda: DeepEvalFaithfulnessJudge(measure=no_score),
        lambda: RagasFaithfulnessJudge(measure=no_score),
    ],
    ids=["deepeval", "ragas"],
)
def test_a_hosted_judge_keeps_its_cache_keys(make):
    judge = make()
    assert judge.serving is None
    assert "serving" not in judge.cache_settings()


def test_building_an_ollama_judge_checks_the_server(monkeypatch: pytest.MonkeyPatch):
    looked_up: list[tuple[str, str | None]] = []

    def fake_fetch(name: str, *, url: str | None = None, transport: Any = None):
        looked_up.append((name, url))
        return INFO

    monkeypatch.setenv("OLLAMA_BASE_URL", "http://gpu-box:11434")
    monkeypatch.setattr(ollama, "fetch_model_info", fake_fetch)
    judge = RagasFaithfulnessJudge("ollama/qwen2.5:7b-instruct", measure=no_score)
    assert looked_up == [("qwen2.5:7b-instruct", "http://gpu-box:11434")]
    assert judge.serving == INFO.serving()


def test_deepeval_sends_its_calls_to_ollama(monkeypatch: pytest.MonkeyPatch):
    import deepeval.metrics
    import deepeval.models

    built: dict[str, Any] = {}

    class FakeOllamaModel:
        def __init__(self, **kwargs: Any) -> None:
            built.update(kwargs)

    class StopError(Exception):
        pass

    class FakeMetric:
        evaluation_cost = 0.0

        def __init__(self, *, model: Any, **_: Any) -> None:
            assert isinstance(model, FakeOllamaModel)

        def measure(self, *_: Any, **__: Any) -> float:
            raise StopError

    monkeypatch.setattr(deepeval.models, "OllamaModel", FakeOllamaModel)
    monkeypatch.setattr(deepeval.metrics, "FaithfulnessMetric", FakeMetric)
    with pytest.raises(StopError):
        deepeval_faithfulness.measure_faithfulness(
            "q", "a", ["p"], model="ollama/qwen2.5:7b-instruct", ollama_url="http://gpu-box:11434"
        )
    assert built == {
        "model": "qwen2.5:7b-instruct",
        "base_url": "http://gpu-box:11434",
        "temperature": 0.0,
    }


def test_ragas_sends_its_calls_to_ollamas_openai_endpoint(monkeypatch: pytest.MonkeyPatch):
    import openai

    ragas_faithfulness._import_metric()  # Makes ragas importable.
    import ragas.llms

    clients: list[dict[str, Any]] = []

    class FakeClient:
        def __init__(self, **kwargs: Any) -> None:
            clients.append(kwargs)

        async def close(self) -> None:
            pass

    class StopError(Exception):
        pass

    def fake_factory(model: str, **kwargs: Any) -> Any:
        clients.append({"factory_model": model})
        raise StopError

    monkeypatch.setattr(openai, "AsyncOpenAI", FakeClient)
    monkeypatch.setattr(ragas.llms, "llm_factory", fake_factory)
    with pytest.raises(StopError):
        ragas_faithfulness.measure_faithfulness(
            "q", "a", ["p"], model="ollama/qwen2.5:7b-instruct", ollama_url="http://gpu-box:11434"
        )
    assert clients == [
        {"base_url": "http://gpu-box:11434/v1", "api_key": "ollama"},
        {"factory_model": "qwen2.5:7b-instruct"},
    ]


# --------------------------------------------------
# the command line
# --------------------------------------------------


def test_a_run_without_a_server_stops_before_it_starts(monkeypatch: pytest.MonkeyPatch, tmp_path):
    def refuse(name: str, *, url: str | None = None, transport: Any = None):
        raise OllamaError(f"can't reach Ollama at {url}")

    monkeypatch.setattr(ollama, "fetch_model_info", refuse)
    result = CliRunner(env={"COLUMNS": "200"}).invoke(
        app,
        [
            "audit",
            "run",
            "--dataset",
            "gold",
            "--judge",
            "ragas-faithfulness",
            "--model",
            "ollama/qwen2.5",
            "--output",
            str(tmp_path / "run"),
        ],
    )
    assert result.exit_code == 2
    assert "can't reach Ollama" in result.output
    assert not (tmp_path / "run").exists()
