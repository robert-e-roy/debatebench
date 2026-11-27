#!/bin/zsh
# Phase A: phi4:14b and qwen3:8b judge the six Bonsai debates (Bonsai server idle).
# Phase B: Bonsai judges the gate transcript (2 cold + 2 warm) and the three ADR-035
#          prep transcripts (warm), with Ollama models unloaded.
P=$HOME/Projects/DebateBench/probe/bonsai
PY=$HOME/Projects/DebateBench/.venv/bin/python
D=$HOME/debates
OL=http://127.0.0.1:11434/v1
BS=http://127.0.0.1:8090/v1
j() { local raw=$1; shift; local s=$(date +%s); $PY $P/capture.py judge $raw "$@" > ${raw%.json}.log 2>&1; echo "$(basename $raw) exit=$? seconds=$(( $(date +%s) - s ))"; }

ollama stop qwen3:14b-16k 2>/dev/null
for r in healthcare-bonsai-pro healthcare-bonsai-con medicaid-bonsai-pro medicaid-bonsai-con morality-bonsai-pro morality-bonsai-con; do
  j $P/raw/$r-judge-phi4.json $D/bonsai/$r/run.yaml          # writes scores.json (phi4:14b, strict_json)
done
ollama stop phi4:14b 2>/dev/null
for r in healthcare-bonsai-pro healthcare-bonsai-con medicaid-bonsai-pro medicaid-bonsai-con morality-bonsai-pro morality-bonsai-con; do
  j $P/raw/$r-judge-q8.json $D/bonsai/$r/run.yaml --model qwen3:8b --output $D/bonsai/$r/scores-q8.json
done
ollama stop qwen3:8b 2>/dev/null

bonsai_restart() {
  pkill -f "alias bonsai-27b-q1"; sleep 3
  (cd $P && HF_HUB_OFFLINE=1 nohup llama-server -m $HOME/models/bonsai/Bonsai-27B-Q1_0.gguf --alias bonsai-27b-q1 --port 8090 -c 16384 -ngl 99 -np 1 --jinja --temp 0.7 --top-p 0.95 --top-k 20 --cache-ram 0 > llama-server.log 2>&1 &)
  until curl -sf localhost:8090/health >/dev/null; do sleep 2; done
}
G=$HOME/Projects/DebateBench/probe/b6/transcript-2026-09-14-gate.json
BJ=(--model bonsai-27b-q1 --base-url $BS --budget 12000 --no-thinking --timeout 1800)
bonsai_restart; j $P/raw/gate-cold-1.json $G "${BJ[@]}" --output $P/gate-bonsai-cold-1.json
j $P/raw/gate-warm-1.json $G "${BJ[@]}" --output $P/gate-bonsai-warm-1.json
bonsai_restart; j $P/raw/gate-cold-2.json $G "${BJ[@]}" --output $P/gate-bonsai-cold-2.json
j $P/raw/gate-warm-2.json $G "${BJ[@]}" --output $P/gate-bonsai-warm-2.json
for r in healthcare-0.6b-pro healthcare-14b-pro medicaid-14b-pro; do
  j $P/raw/$r-judge-bonsai.json $D/prep/$r/transcript.json "${BJ[@]}" --output $D/prep/$r/scores-bonsai.json
done
echo done
