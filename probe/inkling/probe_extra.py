"""Extra checks for inkling-2-mini on Ollama: where do thinking-off tokens go?
Usage: python3 probe_extra.py <base_url> <model>"""
import json, sys, time, urllib.request
BASE, MODEL = sys.argv[1], sys.argv[2]
def call(content, budget, thinking, raw_think=None):
    body = {"model": MODEL, "messages": [{"role": "user", "content": content}],
            "max_completion_tokens": budget, "max_tokens": budget, "stream": False, "seed": 42}
    if not thinking:
        body["reasoning_effort"] = "none"; body["chat_template_kwargs"] = {"enable_thinking": False}
    t = time.monotonic()
    req = urllib.request.Request(BASE + "/chat/completions", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    p = json.load(urllib.request.urlopen(req, timeout=900))
    m = p["choices"][0]["message"]
    return {"budget": budget, "thinking": thinking, "s": round(time.monotonic()-t,1), "finish": p["choices"][0]["finish_reason"],
            "usage": p["usage"]["completion_tokens"], "content_chars": len(m.get("content") or ""),
            "reasoning_chars": len(m.get("reasoning") or ""), "content_head": (m.get("content") or "")[:200]}
rows = []
q = "In five sentences, argue that government should provide universal health care."
for b, th in [(20, False), (60, False), (400, False), (400, False), (400, True), (2000, True)]:
    r = call(q, b, th); rows.append(r); print(json.dumps(r))
json.dump(rows, open("probe-extra-rows.json", "w"), indent=1)
