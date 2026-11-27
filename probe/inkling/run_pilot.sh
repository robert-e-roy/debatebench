#!/bin/zsh
# Pilot: healthcare-inkling-pro (inkling-2-mini-16k pro vs qwen3:14b-16k con), raw payloads captured.
# Both on Ollama, which unloads one to load the other (they do not co-reside in 32 GB).
P=$HOME/Projects/DebateBench/probe/inkling
B=$HOME/Projects/DebateBench/probe/bonsai
PY=$HOME/Projects/DebateBench/.venv/bin/python
D=$HOME/debates/inkling
r=${1:-healthcare-inkling-pro}
cd $D/$r || exit 1
s=$(date +%s)
$PY $B/capture.py debate $P/raw/$r-debate.json run.yaml > debate.stderr.log 2>&1
echo "$r debate exit=$? seconds=$(( $(date +%s) - s ))"
sysctl vm.swapusage; ollama ps
