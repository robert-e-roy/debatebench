"""Per-reply token accounting from a capture.py raw file.

inkling-2-mini on Ollama spends tokens with thinking off that reach neither
`content` nor `reasoning` (probe-extra-rows.json, native-think-rows.txt). The
only instrument is completion_tokens against what came back, so this prints
both, plus chars/token: ~4-5 is normal English, ~2 means about half the tokens
were never returned.

Usage: python3 analyze_tokens.py raw/<run>-debate.json [more.json ...]
"""

import json
import sys

for path in sys.argv[1:]:
    print(f"== {path}")
    print(f"{'#':>2} {'model':<22} {'prompt':>6} {'compl':>6} {'content':>8} {'reason':>7} {'c/tok':>5} {'sec':>6} finish")
    for i, row in enumerate(json.load(open(path))):
        p = row["payload"]
        ch = p["choices"][0]
        m = ch["message"]
        u = p.get("usage") or {}
        content = len(m.get("content") or "")
        reason = len(m.get("reasoning") or m.get("reasoning_content") or "")
        ct = u.get("completion_tokens") or 0
        cpt = (content + reason) / ct if ct else 0
        print(f"{i:>2} {p.get('model','?')[:22]:<22} {u.get('prompt_tokens',0):>6} {ct:>6} {content:>8} {reason:>7} "
              f"{cpt:>5.1f} {row['latency_ms']/1000:>6.0f} {ch.get('finish_reason')}")
