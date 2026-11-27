#!/bin/zsh
# Phase A: the five remaining inkling-vs-qwen3:14b-16k debates (pilot healthcare-inkling-pro already ran).
# Phase B: phi4:14b (run.yaml's judge block) and qwen3:8b judge all six.
# Phase C: inkling judges the B6 gate transcript (2 cold + 2 warm) and the three ADR-035 prep transcripts.
# Every stderr goes to a log file; round 3 lost phi4's failure reasons to /dev/null.
P=$HOME/Projects/DebateBench/probe/inkling
B=$HOME/Projects/DebateBench/probe/bonsai
PY=$HOME/Projects/DebateBench/.venv/bin/python
D=$HOME/debates
I=inkling-2-mini-16k
OL=http://127.0.0.1:11434/v1
state() { echo "   $(sysctl -n vm.swapusage)"; ollama ps | tail -n +2 | sed 's/^/   ollama ps: /'; }
j() { local raw=$1; shift; local s=$(date +%s); $PY $B/capture.py judge $raw "$@" > ${raw%.json}.log 2>&1; echo "$(basename $raw) exit=$? seconds=$(( $(date +%s) - s ))"; }
ALL=(healthcare-inkling-pro healthcare-inkling-con medicaid-inkling-pro medicaid-inkling-con morality-inkling-pro morality-inkling-con)

for r in healthcare-inkling-con medicaid-inkling-pro medicaid-inkling-con morality-inkling-pro morality-inkling-con; do
  cd $D/inkling/$r || exit 1
  s=$(date +%s)
  $PY $B/capture.py debate $P/raw/$r-debate.json run.yaml > debate.stderr.log 2>&1
  echo "$r debate exit=$? seconds=$(( $(date +%s) - s ))"; state
done
ollama stop $I 2>/dev/null; ollama stop qwen3:14b-16k 2>/dev/null
for r in $ALL; do j $P/raw/$r-judge-phi4.json $D/inkling/$r/run.yaml; done
ollama stop phi4:14b 2>/dev/null
for r in $ALL; do j $P/raw/$r-judge-q8.json $D/inkling/$r/run.yaml --model qwen3:8b --output $D/inkling/$r/scores-q8.json; done
ollama stop qwen3:8b 2>/dev/null

G=$HOME/Projects/DebateBench/probe/b6/transcript-2026-09-14-gate.json
IJ=(--model $I --base-url $OL --budget 12000 --no-thinking --timeout 1800)
ollama stop $I 2>/dev/null; sleep 3; j $P/raw/gate-cold-1.json $G $IJ --output $P/gate-inkling-cold-1.json; state
j $P/raw/gate-warm-1.json $G $IJ --output $P/gate-inkling-warm-1.json
ollama stop $I 2>/dev/null; sleep 3; j $P/raw/gate-cold-2.json $G $IJ --output $P/gate-inkling-cold-2.json
j $P/raw/gate-warm-2.json $G $IJ --output $P/gate-inkling-warm-2.json
for r in healthcare-0.6b-pro healthcare-14b-pro medicaid-14b-pro; do
  j $P/raw/$r-judge-inkling.json $D/prep/$r/transcript.json $IJ --output $D/prep/$r/scores-inkling.json; state
done
echo done
