"""Serving a judge's model locally with Ollama.

Ollama is where a judge's model runs, not a judge: the faithfulness judges keep their metric and
only send its LLM calls to a local Ollama server instead of OpenAI. A model is chosen with an
``ollama/`` prefix, as in ``--model ollama/qwen2.5:7b-instruct``. Local calls cost nothing, so a
large audit can run overnight for free on a consumer GPU (docs/ollama.md).

The server is ``OLLAMA_BASE_URL``, else ``http://localhost:11434``. Inside the Docker stack it is
``http://ollama:11434``.

When a judge is built, ``fetch_model_info`` asks the server which model the name points to, so
the run records the exact weights it was judged with: their digest, quantization and size. A
judge with a model that isn't pulled, or a server that isn't running, fails then, before anything
is generated or scored.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

import httpx

PREFIX = "ollama/"
DEFAULT_BASE_URL = "http://localhost:11434"
# One call at a time: a second model instance or a doubled KV cache can run a consumer GPU out of
# memory. Raise it with --concurrency when the server is set to serve more (OLLAMA_NUM_PARALLEL).
DEFAULT_MAX_CONCURRENCY = 1
# Listing models is instant; this only stops a wrong address from hanging the command.
_TAGS_TIMEOUT_S = 10.0


class OllamaError(ValueError):
    """The Ollama server can't be reached, or doesn't have the model."""


@dataclass(frozen=True, slots=True)
class OllamaModelInfo:
    """Which weights an Ollama model name points to on a server."""

    name: str  # As the server lists it, with its tag: "qwen2.5:7b-instruct", "llama3.2:latest".
    digest: str
    quantization: str | None
    parameter_size: str | None
    family: str | None

    def serving(self) -> dict[str, str | None]:
        """What a run records about how its judge's model was served (see ``Judge.serving``)."""
        return {
            "backend": "ollama",
            "model": self.name,
            "digest": self.digest,
            "quantization": self.quantization,
            "parameter_size": self.parameter_size,
        }


def model_name(model: str) -> str | None:
    """The Ollama model ``model`` names, or None when it isn't an ``ollama/`` model.

    Raises:
        OllamaError: if ``model`` is just the prefix.
    """
    if not model.startswith(PREFIX):
        return None
    name = model[len(PREFIX) :].strip()
    if not name:
        raise OllamaError(f"{model!r} names no Ollama model; write it as ollama/<model>")
    return name


def base_url() -> str:
    """The Ollama server judges talk to: ``OLLAMA_BASE_URL``, else the local default."""
    return (os.environ.get("OLLAMA_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")


def _with_tag(name: str) -> str:
    # Ollama reads a name without a tag as its "latest" tag, and lists it that way.
    return name if ":" in name.rsplit("/", 1)[-1] else f"{name}:latest"


def fetch_model_info(
    name: str, *, url: str | None = None, transport: httpx.BaseTransport | None = None
) -> OllamaModelInfo:
    """Look ``name`` up on the Ollama server at ``url`` (default ``base_url()``).

    ``transport`` replaces the network, for tests.

    Raises:
        OllamaError: if the server can't be reached or answers oddly, or hasn't pulled ``name``.
    """
    url = (url or base_url()).rstrip("/")
    try:
        with httpx.Client(base_url=url, timeout=_TAGS_TIMEOUT_S, transport=transport) as client:
            response = client.get("/api/tags")
            response.raise_for_status()
            listed = response.json()["models"]
    except httpx.HTTPError as exc:
        raise OllamaError(
            f"can't reach Ollama at {url} ({exc}). Start it with `ollama serve`, or "
            "`docker compose --profile models up -d ollama`, or set OLLAMA_BASE_URL."
        ) from exc
    except (ValueError, KeyError, TypeError) as exc:
        raise OllamaError(f"{url} didn't answer like an Ollama server: {exc!r}") from exc

    wanted = _with_tag(name)
    for entry in listed if isinstance(listed, list) else []:
        if not isinstance(entry, dict):
            continue
        if wanted not in (entry.get("name"), entry.get("model")):
            continue
        digest = entry.get("digest")
        if not isinstance(digest, str) or not digest:
            raise OllamaError(f"Ollama at {url} lists {wanted!r} without a digest")
        details = entry.get("details") if isinstance(entry.get("details"), dict) else {}
        return OllamaModelInfo(
            name=wanted,
            digest=digest,
            quantization=details.get("quantization_level") or None,
            parameter_size=details.get("parameter_size") or None,
            family=details.get("family") or None,
        )
    raise OllamaError(
        f"Ollama at {url} hasn't pulled {wanted!r}. Pull it with `ollama pull {name}` "
        f"(in Docker: `docker compose exec ollama ollama pull {name}`)."
    )
