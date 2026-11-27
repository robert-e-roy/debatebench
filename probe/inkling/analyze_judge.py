"""Compare inkling-as-judge against earlier judges on identical transcripts.

Gate transcript (probe/b6/transcript-2026-09-14-gate.json): inkling's four draws
against qwen3:8b warm/cold (statetest-*) and qwen3:14b (q14-*).
Prep transcripts (debates/prep/*): scores-bonsai.json against scores-p14-on.json
(phi4:14b) and scores-q8-on.json (qwen3:8b), all with strict JSON.

Reports: parse ok, totals and winner, claim count, verdict counts, whether all
four verdicts appear, and how many `contradicted` cite the OTHER side's evidence.

Usage: python3 analyze_judge.py
"""

import collections
import hashlib
import json
import os

B6 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "b6")
HERE = os.path.dirname(os.path.abspath(__file__))
PREP = os.path.expanduser("~/debates/prep")
VERDICTS = ("supported", "contradicted", "unsupported", "not_checkable")


def evidence_owner(transcript):
    owner = {}
    for turn in transcript["turns"]:
        for e in turn.get("evidence") or []:
            owner[e["id"]] = turn["side_index"]
    return owner


def row(label, score_path, owner):
    if not os.path.exists(score_path):
        return f"| {label} | missing | | | | | | |"
    s = json.load(open(score_path))
    claims = (s.get("fact_check") or {}).get("claims", [])
    c = collections.Counter(x["verdict"] for x in claims)
    cross = sum(1 for x in claims if x["verdict"] == "contradicted"
                and any(owner.get(i) not in (None, x["side_index"]) for i in x["evidence_ids"]))
    totals = "/".join(str(x["total"]) for x in s["sides"])
    digest = hashlib.sha256(json.dumps(s.get("fact_check"), sort_keys=True).encode()).hexdigest()[:10]
    return (f"| {label} | {s['judge_model']} | {totals} | {s['winner']} | {len(claims)} | "
            + " / ".join(str(c[v]) for v in VERDICTS)
            + f" | {sum(1 for v in VERDICTS if c[v])} of 4 | {cross} | {digest} |")


HEAD = ("| draw | judge | totals pro/con | winner | claims | sup / contra / unsup / not_chk | "
        "labels used | cross-side contradicted | ledger digest |\n|---|---|---|---|---|---|---|---|---|")

gate = json.load(open(f"{B6}/transcript-2026-09-14-gate.json"))
owner = evidence_owner(gate)
print("### Gate transcript (carbon tax)\n")
print(HEAD)
for label in ("cold-1", "warm-1", "cold-2", "warm-2"):
    print(row(f"inkling {label}", f"{HERE}/gate-inkling-{label}.json", owner))
for f in ("statetest-warm", "statetest-cold", "q14-warm-1", "q14-cold-1"):
    print(row(f, f"{B6}/{f}.json", owner))

for run in ("healthcare-0.6b-pro", "healthcare-14b-pro", "medicaid-14b-pro"):
    t = json.load(open(f"{PREP}/{run}/transcript.json"))
    owner = evidence_owner(t)
    print(f"\n### {run}\n")
    print(HEAD)
    for f in ("scores-inkling", "scores-bonsai", "scores-p14-on", "scores-q8-on"):
        print(row(f, f"{PREP}/{run}/{f}.json", owner))
