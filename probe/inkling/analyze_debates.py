"""Summarise the six inkling-vs-qwen3:14b debates: per-turn tokens, hit_budget,
hidden thinking (from raw/), and per-side totals. Prints markdown tables.

Usage: python3 analyze_debates.py [run-dir [raw-prefix]]
  round 3: python3 analyze_debates.py ~/debates/bonsai-q36 q36-
"""

import json
import os

import sys
D = os.path.expanduser(sys.argv[1]) if len(sys.argv) > 1 else os.path.expanduser("~/debates/inkling")
PFX = sys.argv[2] if len(sys.argv) > 2 else ""
P = os.path.dirname(os.path.abspath(__file__))
RUNS = ["healthcare-inkling-pro", "healthcare-inkling-con", "medicaid-inkling-pro",
        "medicaid-inkling-con", "morality-inkling-pro", "morality-inkling-con"]


def hidden(raw_path):
    """Per-reply hidden-thinking characters, in call order, keyed by server."""
    if not os.path.exists(raw_path):
        return None
    out = []
    for r in json.load(open(raw_path)):
        m = r["payload"]["choices"][0]["message"]
        th = m.get("reasoning_content") or m.get("reasoning") or ""
        out.append({"server": "llama" if ":8090" in r["url"] else "ollama",
                    "completion": r["payload"]["usage"]["completion_tokens"],
                    "content_chars": len(m.get("content") or ""),
                    "thinking_chars": len(th), "latency_ms": r.get("latency_ms", 0)})
    return out


print("| run | phase | side | model | tokens | answer chars | hidden thinking chars | hit_budget | seconds |")
print("|---|---|---|---|---|---|---|---|---|")
for run in RUNS:
    t = json.load(open(f"{D}/{run}/transcript.json"))
    sides = t["run"]["sides"]
    raw = hidden(f"{P}/raw/{PFX}{run}-debate.json")
    if raw is None and not PFX and run == "healthcare-inkling-pro":
        raw = hidden(f"{P}/raw/healthcare-inkling-pro-prep-replay.json")  # prep + short opening only
    for i, turn in enumerate(t["turns"]):
        model = sides[turn["side_index"]]["model"]
        server = "llama" if model.startswith("bonsai-") else "ollama"
        th = "n/a"
        secs = round(turn["latency_ms"] / 1000)
        if raw is not None and i < len(raw) and raw[i]["server"] == server \
                and raw[i]["completion"] == turn["usage"]["completion_tokens"]:
            th = raw[i]["thinking_chars"]
            secs = round(turn["latency_ms"] / 1000)
        print(f"| {run} | {turn['phase']} | {sides[turn['side_index']]['side']} | {model} | "
              f"{turn['usage']['completion_tokens']} | {len(turn['text'])} | {th} | {turn['hit_budget']} | {secs} |")
