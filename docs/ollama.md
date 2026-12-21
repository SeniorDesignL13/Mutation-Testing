# Judging with a local model (Ollama)

The faithfulness judges can send their LLM calls to a model served on your own GPU by
[Ollama](https://ollama.com) instead of OpenAI. Local calls cost nothing, so a full-corpus audit can
run overnight for free. Pick the model with an `ollama/` prefix:

```bash
uv run mtlj audit run --dataset corpus-v1 --judge deepeval-faithfulness \
  --model ollama/qwen2.5:7b-instruct
```

The judge keeps its metric (DeepEval's or Ragas's prompts, verdicts and scoring); only the model
answering them changes. `ollama/qwen2.5:7b-instruct` with DeepEval is therefore a different judge
from `gpt-4o-mini` with DeepEval, with its own detection rates and its own run.

## Set up

1. **Start Ollama.** Either install it from https://ollama.com and it runs in the background, or
   use the Docker stack's service:

   ```bash
   docker compose --profile models up -d ollama
   ```

   For the Docker service to use an NVIDIA GPU, uncomment the `deploy:` block under `ollama` in
   `compose.yaml` (needs the NVIDIA Container Toolkit, or Docker Desktop with WSL 2 on Windows).
   Without it, Ollama runs on the CPU: fine for trying it, far too slow for an audit.

2. **Pull a model** (once; it stays in the `ollama_data` volume or `~/.ollama`):

   ```bash
   ollama pull qwen2.5:7b-instruct                                # native install
   docker compose exec ollama ollama pull qwen2.5:7b-instruct     # Docker
   ```

3. **Give it a large enough context.** A faithfulness call holds the passages, the answer and
   the metric's instructions, which can pass 4,000 tokens. Ollama cuts off a longer prompt
   *silently* at its context length, and the judge would then score an answer against half its
   passages. The Docker service sets `OLLAMA_CONTEXT_LENGTH=8192`. For a native install, set the
   same environment variable before starting Ollama (on Windows: Settings > System > About >
   Advanced system settings > Environment Variables, then restart Ollama from the tray).

4. **Point mtlj at it**, if it isn't at `http://localhost:11434`: set `OLLAMA_BASE_URL`, e.g.
   `http://ollama:11434` for code running inside the Docker stack, or another machine's address
   to use its GPU.

No API key is needed.

## What a run records

When the judge is built, mtlj asks the server which weights the name points to. A model that
isn't pulled, or a server that isn't running, stops the command there, before anything is
generated or scored, with the command that fixes it.

`results.json` records them under `run.judge.serving`, and `mtlj audit show` prints them:

```json
"serving": {
  "backend": "ollama",
  "model": "qwen2.5:7b-instruct",
  "digest": "sha256:<the 64 hex digits Ollama lists>",
  "quantization": "Q4_K_M",
  "parameter_size": "7.6B",
  "context_length": 8192
}
```

`context_length` is the context the server runs the model with, in tokens. The server decides
it (`OLLAMA_CONTEXT_LENGTH`, or a `num_ctx` in the model's Modelfile), so mtlj loads the model
when the judge is built and reads it from `/api/ps`. An Ollama too old to report it gives `null`
and a warning: update Ollama, or use `--refresh-cache` after changing the context length.

The response cache and `audit resume` key on the digest, quantization and context length too. So
pulling another quantization under the same name, or changing `OLLAMA_CONTEXT_LENGTH`, never
reuses the old scores, and a run can't be resumed with different weights or a different context
than it started with. The server's address isn't part of the key, so the
same weights on a teammate's machine share a cache.

## Limits

A local judge defaults to **one call at a time** and **no rate limit**: a second request in
flight can run a consumer GPU out of memory, and there's no API to stay under. If the server is
set to serve several requests at once (`OLLAMA_NUM_PARALLEL`) and the GPU has room, raise it with
`--concurrency` or `concurrency` in the audit file.

Speed is roughly what the GPU does for one request at a time. DeepEval makes about 3 calls per
scoring and Ragas 2, so a full corpus-v1 audit is tens of thousands of calls: time a `--limit 20`
run first and scale up.

## Models

Both judges ask Ollama for JSON in a fixed shape (DeepEval through Ollama's `format` schema,
Ragas through its OpenAI-compatible endpoint in JSON mode), so a model must follow
instructions and produce valid JSON reliably. Small models (under about 3B parameters) often
don't, and those scorings end as errors in `evaluations.jsonl`.

| Model | Size (Q4_K_M) | GPU memory | Status |
|---|---|---|---|
| `qwen2.5:7b-instruct` | 4.7 GB | 8 GB | Suggested default; **verified** on an RTX 4080 SUPER (16 GB), Windows 11, native Ollama 0.40.22: 0 of 230 scorings failed; about 11 s a scoring with DeepEval, 6.5 s with Ragas |
| `llama3.1:8b` | 4.9 GB | 8 GB | Should work; not yet verified |
| `qwen2.5:14b-instruct` | 9.0 GB | 12–16 GB | Stronger; not yet verified |

Any other model Ollama serves can be named the same way. When a model has been run end to end on
team hardware, move it to "verified" here with the GPU, the run's error rate and its speed.

## Verifying a model on a GPU

This is the end-to-end check MTLJ-92 asks for. Do it once per model and GPU before trusting a
model for real audits. It needs an NVIDIA GPU with 8 GB or more, and about 6 GB of disk for the
model.

1. **Get the code.** In your clone:

   ```bash
   git fetch origin
   git switch mtlj-74-readme-quickstart   # has the Ollama work and the new README
   uv sync
   ```

   Once #99 and #100 are merged, use `main` instead.

2. **Check the GPU.** `nvidia-smi` should list your card and its memory.

3. **Start Ollama**, natively (simplest on Windows) or in Docker:
   - **Native:** install it from https://ollama.com. Set the user environment variable
     `OLLAMA_CONTEXT_LENGTH` to `8192` (see step 3 of [Set up](#set-up)), then quit Ollama from
     the tray and start it again so it picks the variable up.
   - **Docker:** uncomment the `deploy:` block under `ollama` in `compose.yaml` (don't commit
     that), then `docker compose --profile models up -d ollama`. Prefix the `ollama` commands
     below with `docker compose exec`.

4. **Pull the model and check it runs on the GPU:**

   ```bash
   ollama pull qwen2.5:7b-instruct
   ollama run qwen2.5:7b-instruct "Reply with OK."
   ollama ps
   ```

   `ollama ps` should say `100% GPU` in the PROCESSOR column. If it says CPU, or a CPU/GPU
   split, the model doesn't fit or the GPU isn't being used: stop here and report that.

5. **Audit 3 gold records with each judge.** Each takes roughly 10-30 minutes; note how long:

   ```bash
   uv run mtlj audit run --dataset gold --limit 3 --judge deepeval-faithfulness --model ollama/qwen2.5:7b-instruct --output runs/ollama-deepeval
   uv run mtlj audit run --dataset gold --limit 3 --judge ragas-faithfulness --model ollama/qwen2.5:7b-instruct --output runs/ollama-ragas
   ```

   No API key is needed. The first line printed should say `1 at a time, no rate limit`.

6. **Check each run.** It passes when:
   - the printed `Judge:` line says `served by ollama, Q4_K_M, 7.6B` (or the quantization and
     size `ollama list` shows);
   - `Scorings:` shows 0 failed, or only a few. If more than a few failed, the `error_type` and
     `error` fields of the failed rows in `runs/ollama-*/evaluations.jsonl` say why;
   - `runs/ollama-*/results.json` has a `"serving"` block under `run.judge` with a `digest`;
   - `Status: complete`.

7. **Report** in a comment on the PR (#99, or #100 if #99 is merged): the GPU and its memory,
   Windows or Linux, native or Docker, how long each run took, each run's `Judge:` and
   `Scorings:` lines, and anything that went wrong. Then move `qwen2.5:7b-instruct` to
   "verified" in the [Models](#models) table with those numbers.

## Tests

Tests never call Ollama. `tests/judges/test_ollama.py` runs both judges against a fake server, and
the judges' replay tests cover the metrics themselves (see [Record and replay](fixtures.md)).
