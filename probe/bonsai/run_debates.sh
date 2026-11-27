#!/bin/zsh
# Run the five remaining Bonsai-vs-qwen3:14b debates with raw replies captured.
# The pilot (healthcare-bonsai-pro) ran plain; its prep replay is in raw/.
P=$HOME/Projects/DebateBench/probe/bonsai
PY=$HOME/Projects/DebateBench/.venv/bin/python
for r in healthcare-bonsai-con medicaid-bonsai-pro medicaid-bonsai-con morality-bonsai-pro morality-bonsai-con; do
  cd $HOME/debates/bonsai/$r || exit 1
  s=$(date +%s)
  $PY $P/capture.py debate $P/raw/$r-debate.json run.yaml > debate.stderr.log 2>&1
  echo "$r exit=$? seconds=$(( $(date +%s) - s ))"
done
