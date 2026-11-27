"""Tabulate judge results for the Bonsai debates: per run, each side's model,
total, per-dimension scores, winner, and the fact-check verdict counts.

Usage: python3 analyze_scores.py [--dir RUN_DIR] [score-file-name ...]   (default: scores.json scores-q8.json)
"""

import collections
import json
import os
import sys

args = sys.argv[1:]
D = os.path.expanduser("~/debates/bonsai")
if args[:1] == ["--dir"]:
    D, args = os.path.expanduser(args[1]), args[2:]
files = args or ["scores.json", "scores-q8.json"]

for fname in files:
    print(f"\n### {fname}\n")
    print("| run | judge | pro model | pro total | con model | con total | winner (model) | reason | verdicts (pro side) | verdicts (con side) |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for run in sorted(os.listdir(D)):
        path = f"{D}/{run}/{fname}"
        if not os.path.exists(path):
            continue
        s = json.load(open(path))
        t = json.load(open(f"{D}/{run}/transcript.json"))
        models = {x["side"]: x["model"] for x in t["run"]["sides"]}
        totals = {x["side"]: x["total"] for x in s["sides"]}
        v = {0: collections.Counter(), 1: collections.Counter()}
        for c in (s.get("fact_check") or {}).get("claims", []):
            v[c["side_index"]][c["verdict"]] += 1
        fmt = lambda c: ", ".join(f"{k} {n}" for k, n in sorted(c.items())) or "none"
        w = s["winner"]
        print(f"| {run} | {s['judge_model']} | {models['pro']} | {totals['pro']} | {models['con']} | "
              f"{totals['con']} | {w} ({models.get(w, 'tie')}) | {s['winner_reason']} | {fmt(v[0])} | {fmt(v[1])} |")
