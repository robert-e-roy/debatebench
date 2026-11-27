"""Probe llama-server against the behaviours debatebench's adapter relies on.

llama-server is not one of the three servers in BACKEND-PROBE-RESULTS.md, so
before any Bonsai run is trusted, check each assumption the adapter makes:
budget cap, usage present, seed determinism, response_format honoured, and the
ADR-033 thinking-off fields. Each request body mirrors what openai_compat.py
sends. Writes one JSON row per check to probe-rows.json.

Usage: python3 probe_server.py http://127.0.0.1:8090/v1 bonsai-27b-q1
"""

import json
import sys
import time
import urllib.error
import urllib.request

BASE, MODEL = sys.argv[1], sys.argv[2]
URL = BASE.rstrip("/") + "/chat/completions"


def call(messages, budget, *, seed=None, schema=None, thinking=True):
    body = {
        "model": MODEL,
        "messages": messages,
        "max_completion_tokens": budget,
        "max_tokens": budget,
        "stream": False,
    }
    if seed is not None:
        body["seed"] = seed
    if schema is not None:
        body["response_format"] = {
            "type": "json_schema",
            "json_schema": {"name": "debatebench_reply", "strict": True, "schema": schema},
        }
    if not thinking:
        body["reasoning_effort"] = "none"
        body["chat_template_kwargs"] = {"enable_thinking": False}
    req = urllib.request.Request(URL, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    t = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=900) as r:
            payload = json.load(r)
            status = r.status
    except urllib.error.HTTPError as e:
        return {"status": e.code, "error": e.read().decode()[:500]}
    msg = payload["choices"][0]["message"]
    return {
        "status": status,
        "seconds": round(time.monotonic() - t, 1),
        "content": msg.get("content"),
        "reasoning": msg.get("reasoning"),
        "reasoning_content": msg.get("reasoning_content"),
        "finish_reason": payload["choices"][0].get("finish_reason"),
        "usage": payload.get("usage"),
        "timings": payload.get("timings"),
    }


def short(r):
    out = dict(r)
    for k in ("content", "reasoning", "reasoning_content"):
        v = out.get(k)
        if isinstance(v, str):
            out[k + "_chars"] = len(v)
            out[k] = v[:300]
    return out


rows = []
essay = [{"role": "user", "content": "Write a long essay on the history of the printing press."}]

# 1. Budget cap with both fields at 20, thinking off so all tokens are answer.
r = call(essay, 20, thinking=False)
rows.append({"check": "budget_cap_20_thinking_off", "pass": bool(r.get("usage")) and r["usage"]["completion_tokens"] <= 20, **short(r)})

# 2. Budget cap with thinking on (default): is thinking counted, where does it land?
r = call(essay, 200)
rows.append({"check": "budget_cap_200_thinking_on", "pass": bool(r.get("usage")) and r["usage"]["completion_tokens"] <= 200, **short(r)})

# 3. Thinking off: accepted (no HTTP 400), and no reasoning returned.
q = [{"role": "user", "content": "What is 17 * 23? Answer with the number only."}]
r = call(q, 400, thinking=False)
rows.append({"check": "thinking_off_accepted", "pass": r["status"] == 200 and not (r.get("reasoning_content") or r.get("reasoning")), **short(r)})

# 4. Seed determinism: two identical requests, seed 42, thinking off.
a = call(essay, 120, seed=42, thinking=False)
b = call(essay, 120, seed=42, thinking=False)
rows.append({"check": "seed_identical", "pass": a.get("content") == b.get("content"),
             "a": a.get("content", "")[:200], "b": b.get("content", "")[:200]})

# 5. response_format json_schema with an enum the model would not pick freely.
schema = {"type": "object", "additionalProperties": False, "required": ["verdict", "ids"],
          "properties": {"verdict": {"enum": ["supported", "contradicted", "unsupported", "not_checkable"]},
                         "ids": {"type": "array", "items": {"enum": ["am-3", "am-4"]}}}}
ask = [{"role": "user", "content": "Is the sky green? Reply in prose, a few sentences, no JSON."}]
r = call(ask, 300, schema=schema, thinking=False)
ok = False
try:
    obj = json.loads(r.get("content") or "")
    ok = obj.get("verdict") in schema["properties"]["verdict"]["enum"] and all(i in ("am-3", "am-4") for i in obj.get("ids", []))
except (json.JSONDecodeError, AttributeError):
    pass
rows.append({"check": "response_format_honoured", "pass": ok, **short(r)})

with open("probe-rows.json", "w") as f:
    json.dump(rows, f, indent=2)
for row in rows:
    print(row["check"], "PASS" if row["pass"] else "FAIL")
