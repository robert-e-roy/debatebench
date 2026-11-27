"""Run `debate` or `judge` with every raw server reply saved.

The adapter keeps only `content` and usage, and drops `reasoning_content`
(llama-server) and `reasoning` (Ollama). This wrapper records the whole payload
so hidden thinking can be measured. It changes nothing the run sends or writes.

Usage: python capture.py {debate|judge} raw-out.json <args for that command...>
"""

import json
import sys

import debatebench.openai_compat as oc

command, out, args = sys.argv[1], sys.argv[2], sys.argv[3:]
raw = []
_orig = oc._parse


def _spy(payload, latency_ms, url):
    raw.append({"url": url, "latency_ms": latency_ms, "payload": payload})
    return _orig(payload, latency_ms, url)


oc._parse = _spy

if command == "debate":
    from debatebench.cli import main
else:
    from debatebench.judge_cli import main

rc = 1
try:
    rc = main(args)
finally:
    with open(out, "w") as f:
        json.dump(raw, f, indent=1)
sys.exit(rc)
