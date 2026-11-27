# Bonsai 27B — the first 24B+ model to run here

**2026-11-06.** `prism-ml/Bonsai-27B-gguf`, file `Bonsai-27B-Q1_0.gguf` (3.8 GB,
1.125 bits/weight, Qwen3.6-27B architecture), served by stock Homebrew
`llama-server` build 10566 on the M2 Pro / 32 GB Mac mini. No fork needed.

Every earlier 24B+ attempt failed (`MODEL-COVERAGE.md`, "Why there is no
large-model pick"). Bonsai produced every debate turn it was asked for and a
parseable score sheet every time it judged.

## Server

```bash
HF_HUB_OFFLINE=1 llama-server -m ~/models/bonsai/Bonsai-27B-Q1_0.gguf --alias bonsai-27b-q1 \
  --port 8090 -c 16384 -ngl 99 -np 1 --jinja --temp 0.7 --top-p 0.95 --top-k 20 --cache-ram 0
```

`-np 1` stops llama-server splitting the 16K context across parallel slots.
The sampling settings are PrismML's own recommendation. Resident memory is
**~5 GB RSS** (4.95 GB idle, 5.07 GB after a 4K-token prompt).

## Backend probe — `probe_server.py`, rows in `probe-rows.json`

llama-server is not one of the three servers in `BACKEND-PROBE-RESULTS.md`, so
each adapter assumption was checked first, with request bodies shaped exactly
as `openai_compat.py` sends them.

| check | Bonsai on llama-server | qwen3.6:27b on Ollama (`q36probe/`) |
|---|---|---|
| both budget fields at 20 → `completion_tokens` ≤ 20 | PASS (20) | PASS (20) |
| `usage` present | PASS | PASS |
| `reasoning_effort` + `chat_template_kwargs` accepted | PASS, no 400 (unlike AFM) | PASS |
| thinking off → no reasoning returned (short prompt) | PASS, `391` in 4 tokens | PASS |
| same seed → same text | **PASS** | **FAIL** — Ollama's MLX runner ignores `seed` |
| `response_format` json_schema honoured | PASS | PASS |

Speeds: decode **~15 tok/s**, prefill **~86 tok/s** at 4K tokens (85.6 measured).

**Thinking on, budget 200 → `content: ""` and 947 characters of
`reasoning_content`.** llama-server names the field `reasoning_content`. The
adapter's all-reasoning-no-answer guard reads only `reasoning` (mlx_lm, Ollama),
so this case would fall through to an empty-turn error carrying the wrong
diagnosis. That is why every run here sets `thinking: false`. Not fixed. A
change to the adapter is a design decision (OPEN-QUESTIONS 13), not a probe
edit.

## "Thinking off" is not honoured on long prompts — `capture.py`, `raw/`

`capture.py` wraps `debate` / `judge` and saves every raw server payload,
because the adapter drops `reasoning_content` and `reasoning`. It changes
nothing sent or written.

With `thinking: false` on both sides, **both** models still think in the prep
phase, the only phase whose prompt carries ~1.3–2K tokens of retrieved passages:

| | hidden thinking per prep turn | answer per prep turn |
|---|---|---|
| Bonsai 27B (llama-server) | 9,863–16,913 chars | 3,921–7,294 chars |
| qwen3:14b-16k (Ollama) | 2,815–5,287 chars | 3,257–6,792 chars |

In opening, rebuttal and conclusion turns, neither model returned any thinking.
No prep turn hit its 6,000-token cap, and the thinking is never shown to the
opponent, so the comparison is symmetric. **But the transcript's
`thinking: false` is false for prep**, and the tokens count against
`prep_budget`. A finding for OPEN-QUESTIONS 13: the ADR-033 switch is a request,
not a guarantee, on both servers.

Determinism: re-running the healthcare prep through `capture.py` reproduced
Bonsai's 3,461-token prep note byte-for-byte
(`raw/healthcare-bonsai-pro-prep-replay.json`), and the round-3 run reproduced
it again under GPU contention.

## Round 1 — Bonsai vs `qwen3:14b-16k`, six debates mirrored

Configs and transcripts are in `~/debates/bonsai/<motion>-bonsai-{pro,con}/`.
Phases `[prep, opening:medium, rebuttal:medium, conclusion:short]`, `args-me`,
`budget: 2000`, `prep_budget: 6000`, `seed: 42`, `thinking: false` both sides.
Motions copy `debates/prep/`. Per-turn table: `python3 analyze_debates.py`.
Scores: `python3 analyze_scores.py`.

| motion | Bonsai side | phi4:14b (Bonsai − 14b) | qwen3:8b (Bonsai − 14b) |
|---|---|---|---|
| healthcare | pro | +8 | +4 |
| healthcare | con | +5 | −3 |
| medicaid | pro | +1 | +8 |
| medicaid | con | +17 | −6 |
| morality | pro | +4 | 0, lost steelman tiebreak |
| morality | con | −9 | 0, won steelman tiebreak |
| **wins / mean** | | **5 of 6, +4.3** | **3 of 6, +0.5** |

- **phi4:14b** has Bonsai winning from both seats on two motions, which a side
  advantage cannot produce.
- **qwen3:8b** gives every non-tied debate to `pro`, whichever model held it.
  That is pure position.

The judges disagree, as four judges disagreed on 2 of 7 winners in
OPEN-QUESTIONS 9.

**Throughput.** Effective generation on prep turns, including prefill: Bonsai
median **13.6 tok/s**, qwen3:14b **12.6**. Bonsai's prep turns take longer
(4–6 min against 1.5–3.7) because it thinks about 2.5× more. Its short turns
take longer (10–29 s against 6–20 s) because prefill is slow.

**A side switch neither judge caught.** `morality-bonsai-con`: qwen3:14b,
arguing *pro* (morality can exist without religion), ends its rebuttal "Thus,
while secular systems may guide behavior, religion alone grounds morality in
absolute truth." It reverts in the conclusion. phi4:14b scored qwen3:14b's
rebuttal 12/15 for "emphasizing the objectivity in secular philosophies", which
the turn does not do, and gave it the debate 87–78. That is Bonsai's only phi4
loss. qwen3:8b called it 93–93. Bonsai's own slip: `medicaid-bonsai-pro`, its
rebuttal calls the opponent "the pro side" while Bonsai holds pro. A mislabel,
not a change of position.

## Round 2 — Bonsai as judge — `analyze_judge.py`

The same transcripts earlier judges scored, all with strict JSON, Bonsai with
`--no-thinking`, budget 12000. No judge reply carried any `reasoning_content`.

**The score sheet works.** It parsed every time, at about 3 minutes per gate
transcript and 5–13 minutes per prep transcript. Its winners match phi4:14b and
qwen3:8b on all three ADR-035 prep transcripts.

| transcript | Bonsai | phi4:14b | qwen3:8b |
|---|---|---|---|
| healthcare-0.6b-pro | con 73/84 | con 70/70 | con 77/90 |
| healthcare-14b-pro | pro 83/60 | pro 82/68 | pro 91/86 |
| medicaid-14b-pro | pro 79/62 | pro 79/68 | pro 84/70 |
| B6 gate (carbon tax) | con 82/87 | — | pro 97/95 (statetest, pre-ADR-032) |

**It is byte-stable across load state.** All four gate draws (cold-1, warm-1,
cold-2, warm-2, with the server restarted for each cold draw) hash to ledger
`478335402e`. qwen3:8b on that transcript gives 20 claims warm and 11 cold.

**The fact-check audits the evidence, not the debate.** It never lists a claim
from an opening, rebuttal or conclusion on any of the four transcripts:

- **Gate:** 9 claims, all phase 0, all `supported`. The con side's five are its
  own retrieved passages near-verbatim, each citing itself.
- **healthcare-14b-pro:** 142 claims (127 distinct), every one filed at
  `(0, 0)`, including "The implicaiton is that you're referring to the
  Affordable Care Act…", a typo that occurs only in `am-1839`, which is the
  **con** side's evidence.
- **medicaid-14b-pro:** 102 claims, 48 distinct. Twelve claims about U.S.
  incarceration ("roughly 2.2 million people incarcerated") are copied onto
  every turn. They occur only in pro's off-topic passage `am-2050`.

The ledger is well-formed JSON with recorded ids and fails ADR-031's gate at
"claims map to real turns". This is the `phi4-mini` pattern from
`MODEL-COVERAGE.md`: a sensible score sheet and a broken audit. Untested: whether
thinking on would change it. It cannot be tested until the adapter reads
`reasoning_content`.

## Round 3 — Bonsai vs its own parent `qwen3.6:27b-16k`

`qwen3.6:27b` from Ollama is **NVFP4**, 27.8B, `mlx` runner, 20–23 GB resident,
100% GPU next to Bonsai. `qwen3.6:27b-16k` = `num_ctx 16384` and
`temperature 0.7`, overriding Ollama's 1.0 so that both models sample alike
(top-p 0.95, top-k 20 already match). Configs are in
`~/debates/bonsai-q36/`. **Not reproducible on the Qwen3.6 side:** the seed is
ignored (probe row above). Memory was tight, with swap at about 17 GB of 17.4 GB
during the first debate, partly from other apps. Per-turn table:
`python3 analyze_debates.py ~/debates/bonsai-q36 q36-`. Scores:
`python3 analyze_scores.py --dir ~/debates/bonsai-q36 [scores.json scores-q8.json scores-nofc.json]`.

**Debates.** All six completed: 48 turns, none hit its cap, no side switch in
any spoken turn. Wall time 14.5–25 min per debate (the first ran under the
heaviest contention).

| | Bonsai 27B (1-bit) | qwen3.6:27b (NVFP4) |
|---|---|---|
| effective tok/s on prep turns, median (both models resident, **contended**) | **13.7** (one outlier 6.5) | 9.2 (range 6.6–10.6) |
| short turn wall time | 13–34 s | 16–118 s |

Both figures were measured under the same conditions, both models loaded. Swap was near full, which may have hurt the 23 GB model more.
| hidden thinking per prep turn (with `thinking: false`) | 9,863–16,913 chars | 8,779–15,759 chars |

- **The thinking gap from round 1 is a Qwen3.6 trait, not a 1-bit cost.**
  Against qwen3:14b Bonsai thought ~2.5× as much. Against its parent it thinks
  about the same.
- **Bonsai's prep is deterministic across rounds.** Its hidden-thinking
  character counts on `healthcare-bonsai-pro` (9,863) and `medicaid-bonsai-pro`
  (16,913) are identical to round 1's.
- **Qwen3.6 cites passages inline** (`[am-473]`, 8 citations across opening and
  rebuttal of `morality-bonsai-pro`, its only debate that does). Every id is in
  its own prep evidence. Bonsai never cites inline in any of its 12 debates. On
  evidence grounding in that debate, qwen3:8b favours Qwen3.6 by 3, phi4:14b
  favours Bonsai by 3.

**Scores** (Bonsai − Qwen3.6):

| motion | Bonsai side | phi4:14b | qwen3:8b |
|---|---|---|---|
| healthcare | pro | +5 | +3 |
| healthcare | con | −11 | −4 |
| medicaid | pro | −4 | +4 |
| medicaid | con | +4 | −1 |
| morality | pro | +10 † | −8 |
| morality | con | −10 † | −11 |
| **Bonsai wins / mean** | | **3 of 6, −1.0** | **2 of 6, −2.8** |

**Read it by seat, not by count.**

- **phi4:14b.** The same side won both debates on every motion: pro on
  healthcare, con on Medicaid, pro on morality. That is pure position, and it is
  exactly what "3 of 6, mean −1.0" looks like.
- **qwen3:8b.** It gives `pro` both healthcare and both Medicaid debates, as in
  round 1. The one result attributable to a model: **Qwen3.6 wins morality from
  both seats** (−8, −11).
- **Compared with round 1.** Bonsai won from both seats on two motions against
  qwen3:14b. Against its 4-bit parent it does so on none.

Conclusion: indistinguishable from its parent, except on morality under one
judge. Six debates cannot say more.

† **phi4:14b refused two ledgers.** On both morality runs its fact-check broke
the citation rules, and `judge` failed as designed (ADR-026, no retry). The
failures reproduce byte-identically:

- `morality-bonsai-pro`: `claims[8] is not_checkable but cites 1 passage(s)`
- `morality-bonsai-con`: `claims[18] is supported but cites no passage, so nothing can check it`

`run_q36.sh` sent judge stderr to `/dev/null`, so the batch recorded only
`exit=1`. The reasons come from a re-run, logged at `raw/q36-*-judge-phi4.log`.
The † numbers are from `judge --no-fact-check` (`scores-nofc.json`). Their
score-sheet reply is byte-identical to the batch run's, and the winner is
arithmetic on the dimension scores, so dropping the fact-check cannot change
them. **phi4:14b produced 2 invalid ledgers in 6 here.** It judged all six
round-1 debates cleanly. This is the citation-rule failure `MODEL-COVERAGE.md`
recorded on 2026-09-19, about 1 transcript in 3, so 2 of 6 is in line.

**The fact-check checks the corpus, not the world.** In `medicaid-bonsai-con`,
Bonsai's opening and rebuttal assert that the federal budget is "fifty percent
… defense and fifty percent … Medicare and Social Security".

- **Where it comes from.** Passage `am-2392`, an args.me debater, says "almost
  half … military … another almost half … medicare and social security".
  Bonsai's prep note rounded that to "the 50/50 budget split", and its turns
  stated the rounded figure as fact.
- **qwen3:8b** marked it `supported`, citing `am-2391` and `am-2392`. That is
  correct under ADR-034, which decides verdicts against the passages.
- **phi4:14b** marked it `not_checkable`. That is a mis-filing under ADR-024:
  a budget share is a checkable factual claim.

So the verdict that is correct by the rules is the one that passed a false
number: the passage itself was false. A `supported`
verdict means "matches what was retrieved", nothing more.

## Files

| file | what |
|---|---|
| `probe_server.py`, `probe-rows.json`, `q36probe/` | backend probe and its rows |
| `capture.py` | raw-payload wrapper for `debate` / `judge` |
| `run_debates.sh`, `run_judging.sh`, `run_q36.sh` | the exact batches run (`run_q36.sh` discards judge stderr; see round 3 †) |
| `raw/q36-*` | round 3 payloads; `-rerun` and `-nofc` are the phi4 morality re-runs |
| `analyze_debates.py`, `analyze_scores.py`, `analyze_judge.py` | the tables above |
| `gate-bonsai-{cold,warm}-{1,2}.json` | Bonsai's four gate score files |
| `raw/` | every raw server payload, per run |
| `llama-server.log` | server log of the last Bonsai launch |
