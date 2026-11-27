#!/bin/zsh
# Bonsai (1-bit) vs its own parent qwen3.6:27b-16k (NVFP4): six mirrored debates,
# then phi4:14b and qwen3:8b judge each. Waits for run_judging.sh to finish first,
# since both use the single-slot Bonsai server.
P=$HOME/Projects/DebateBench/probe/bonsai
PY=$HOME/Projects/DebateBench/.venv/bin/python
D=$HOME/debates/bonsai-q36
RUNS=(healthcare-bonsai-pro healthcare-bonsai-con medicaid-bonsai-pro medicaid-bonsai-con morality-bonsai-pro morality-bonsai-con)
ollama stop phi4:14b 2>/dev/null; ollama stop qwen3:8b 2>/dev/null
for r in $RUNS; do
  cd $D/$r || exit 1
  s=$(date +%s)
  $PY $P/capture.py debate $P/raw/q36-$r-debate.json run.yaml > debate.stderr.log 2>&1
  echo "q36 $r debate exit=$? seconds=$(( $(date +%s) - s ))"
  ollama ps | tail -n +2 | sed 's/^/   ollama ps: /'
done
ollama stop qwen3.6:27b-16k 2>/dev/null
for r in $RUNS; do
  s=$(date +%s); $PY $P/capture.py judge $P/raw/q36-$r-judge-phi4.json $D/$r/run.yaml > /dev/null 2>&1
  echo "q36 $r phi4 exit=$? seconds=$(( $(date +%s) - s ))"
done
ollama stop phi4:14b 2>/dev/null
for r in $RUNS; do
  s=$(date +%s); $PY $P/capture.py judge $P/raw/q36-$r-judge-q8.json $D/$r/run.yaml --model qwen3:8b --output $D/$r/scores-q8.json > /dev/null 2>&1
  echo "q36 $r q8 exit=$? seconds=$(( $(date +%s) - s ))"
done
echo done
