# One-off GPU check of llama3.1:8b as the judge model. This branch is not meant to be merged.
# Runs inside the ollama/ollama image with /data as a kept volume:
#
#   docker run -d --name mtlj-llama-check --gpus all -v mtlj-llama-check:/data \
#     -v "$PWD/scripts/llama_gpu_check.sh:/job.sh:ro" --entrypoint sh ollama/ollama:0.40.22 /job.sh
#
# Audits 3 gold records with DeepEval, then Ragas, at the pinned commit below (DeepEval 4.2.8).
# If it's stopped, `docker start mtlj-llama-check` carries on from what's already scored.
set -eu
export DEBIAN_FRONTEND=noninteractive OLLAMA_CONTEXT_LENGTH=8192 OLLAMA_MODELS=/data/ollama
export UV_INSTALL_DIR=/data/bin UV_CACHE_DIR=/data/uv UV_PYTHON_INSTALL_DIR=/data/python
export UV_NO_PROGRESS=1 PATH="/data/bin:$PATH"
M="${M:-llama3.1:8b}"; ARGS="${ARGS:---limit 3}"
SHA=8f72ada165f3dbbfd0c82cc6d5ee0c7b29dc101b
mkdir -p /data/logs

echo "== Setting up"
(apt-get update && apt-get install -y git curl ca-certificates) >/data/logs/apt.log 2>&1 || { tail -20 /data/logs/apt.log; exit 1; }
[ -x /data/bin/uv ] || curl -LsSf https://astral.sh/uv/install.sh | env UV_NO_MODIFY_PATH=1 sh >/data/logs/uv.log 2>&1
mkdir -p /data/repo && cd /data/repo
[ -d .git ] || git init -q
git fetch -q --depth 1 https://github.com/SeniorDesignL13/Mutation-Testing.git $SHA
git checkout -q -f FETCH_HEAD
uv sync -q
uv run python -c "import importlib.metadata as m; print('DeepEval', m.version('deepeval'), '/ Ragas', m.version('ragas'))"

echo "== Starting Ollama"
ollama serve >/data/logs/ollama.log 2>&1 &
n=0; until ollama list >/dev/null 2>&1; do n=$((n+1)); [ $n -lt 60 ] || { tail -20 /data/logs/ollama.log; exit 1; }; sleep 1; done
ollama pull "$M" >/data/logs/pull.log 2>&1 || { tail -5 /data/logs/pull.log; exit 1; }
ollama run "$M" "Reply with OK." 2>/data/logs/load.log || { tail -5 /data/logs/load.log; tail -20 /data/logs/ollama.log; exit 1; }
ollama ps | tee /data/logs/ps.txt
if [ -z "${CPU_OK:-}" ] && ! grep -q "100% GPU" /data/logs/ps.txt; then
  echo "STOPPED: the model is not fully on the graphics card."; exit 1
fi

bad=0
for J in deepeval ragas; do
  D=runs/verify-$J; L=/data/logs/$J.log
  echo "== $J: started $(date -u +%H:%M:%S) UTC"
  if [ -f $D/audit.json ]; then
    uv run mtlj audit resume $D --yes >>$L 2>&1 || bad=1
  else
    rm -rf $D
    uv run mtlj audit run --dataset gold $ARGS --judge $J-faithfulness --model "ollama/$M" --output $D --yes >>$L 2>&1 || bad=1
  fi
  echo "== $J: ended $(date -u +%H:%M:%S) UTC"
  [ -f $D/results.json ] || tail -25 $L
done

echo; echo "======== RESULTS, copy from here ========"
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader 2>/dev/null || true
ollama --version; cat /data/logs/ps.txt
for J in deepeval ragas; do
  echo "---- $J"
  uv run mtlj audit show runs/verify-$J || bad=1
  grep -E '"(digest|context_length|quantization)"' runs/verify-$J/results.json || true
done
[ $bad = 0 ] && echo "ALL DONE: both runs completed" || echo "FINISHED WITH PROBLEMS: see above"
exit $bad
