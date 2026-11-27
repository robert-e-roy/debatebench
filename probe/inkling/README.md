# inkling-2-mini — a 26B NVFP4 model, as debater and as judge

**2026-11-26.** `inkling-2-mini:latest` on Ollama 0.40.18 (`inkling2_loop`
architecture, 26.4B, NVFP4, `mlx` runner, renderer/parser `inkling2`, thinking
levels `false/true/none/minimal/low/medium/high/xhigh/max`, default `high`).
M2 Pro / 32 GB Mac mini, the same machine as `probe/bonsai/`.

Served as **`inkling-2-mini-16k`** (`Modelfile` here: `num_ctx 16384` and
nothing else). The base tag loads at 262,144 context. Resident size is
**22–23 GB either way**, so the weights, not the KV cache, set the footprint.
Its Modelfile carries no PARAMETER lines, so sampling is the vendor default.
Unlike round 3 of `probe/bonsai`, it was not matched to 0.7/0.95/20.

## Backend probe: `probe-rows.json`, `probe-extra-rows.json`, `native-think-rows.txt`

`../bonsai/probe_server.py` was run unchanged against Ollama.

| check | result |
|---|---|
| both budget fields at 20 → `completion_tokens` ≤ 20 | PASS (20) |
| `usage` present | PASS |
| `reasoning_effort` + `chat_template_kwargs` accepted | PASS, no 400 |
| same seed → same text | **FAIL**, as with `qwen3.6:27b`: the MLX runner ignores `seed` |
| `response_format` json_schema honoured | PASS |

**With thinking off, tokens are spent that are never returned.** At budget 20
or 60 the reply has empty `content` **and** empty `reasoning`. At 400 it returns
748 chars for 362 tokens (2.1 chars/token). With thinking on at `low`, the same
prompt returns 858 + 1,238 chars for 395 tokens (5.3 chars/token), so the
tokenizer is normal and roughly half the thinking-off tokens are simply not in
the payload. Ollama's native `/api/chat` shows the same thing with
`think: false` (460 tokens, 892 chars) and with `think: "none"` (471 tokens,
840 chars). It is the model or server, not ADR-033's choice of field.

Unlike llama-server's `reasoning_content`, these tokens never reach the
payload, so `capture.py` cannot see them. The only instrument is
`completion_tokens` against returned characters (`analyze_tokens.py`). A
finding for OPEN-QUESTIONS 13; nothing in the adapter was changed.

## Memory: inkling and Bonsai do not co-reside

The first plan was round 3's envelope: Bonsai on llama-server (5 GB) beside the
Ollama model. It failed on the first prep request:
`HTTP 500: mlx runner failed: … Insufficient Memory (kIOGPUCommandBufferCallbackErrorOutOfMemory)`.
`qwen3.6:27b` fitted there at 20–23 GB; inkling at 22 GB plus Bonsai does not.

So the opponent became **`qwen3:14b-16k`**, also on Ollama. Ollama unloads one
model to load the other, and the pairing copies `probe/bonsai` round 1
(Bonsai vs qwen3:14b) exactly. Swap held at 13.0–13.9 GB of 14–15 GB
throughout (`run_batch.sh` logs it per debate). Wall times include model
reloads, so **no throughput figure here is clean**.

## Debates: inkling vs `qwen3:14b-16k`, six mirrored

Configs and transcripts: `~/debates/inkling/<motion>-inkling-{pro,con}/`,
generated from `~/debates/bonsai/*` with only the model and `base_url` swapped.
The settings are therefore identical to Bonsai round 1: phases
`[prep, opening:medium, rebuttal:medium, conclusion:short]`, `args-me`,
`budget: 2000`, `prep_budget: 6000`, `seed: 42`, `thinking: false`.
Per-turn table: `python3 analyze_debates.py`.

All 48 turns completed and none hit its cap. Wall time was 9–21 minutes per
debate.

| inkling turn | completion tokens | answer chars | visible reasoning chars |
|---|---|---|---|
| prep (6) | 1,918–2,670 | 3,063–8,263 | **3,055–6,956** |
| opening (6) | 366–712 | 650–966 | 0 |
| rebuttal (6) | 502–794 | 1,076–1,317 | 0 |
| conclusion (6) | 190–437 | 354–735 | 0 |

- **`thinking: false` is not honoured in prep.** Every prep turn returned
  visible `reasoning`, as with Bonsai and qwen3.6. Prep used at most 45% of
  `prep_budget`.
- **The other turns spend tokens invisibly.** Opening, rebuttal and conclusion
  return 1.2–2.1 chars/token, against 5–6 for qwen3:14b on the same turns. So
  about 60–75% of inkling's generation there is hidden. Harmless at
  `budget: 2000`, but a `short` turn under a few hundred tokens could come back
  empty. The adapter would then report an empty turn, with no hint that the
  budget went to tokens no field carries.

**Scores** (inkling − qwen3:14b):

| motion | inkling side | phi4:14b | qwen3:8b |
|---|---|---|---|
| healthcare | pro | +17 | +8 |
| healthcare | con | +10 † | −5 |
| medicaid | pro | −7 | 0, lost steelman tiebreak |
| medicaid | con | +2 | 0, won steelman tiebreak |
| morality | pro | +12 | +4 |
| morality | con | −4 | +4 |
| **inkling wins / mean** | | **4 of 6, +5.0** | **4 of 6, +1.8** |

**Read it by seat.**

- **phi4:14b.** Inkling wins **healthcare from both seats**. On Medicaid, con
  won both debates; on morality, pro won both. Those two motions are position,
  not model.
- **qwen3:8b.** Inkling wins **morality from both seats** (+4, +4). On
  healthcare, pro won both, the same pro bias this judge showed in both Bonsai
  rounds. Medicaid is two ties, each settled by the steelman tiebreak.
- **Against Bonsai round 1** (same opponent, same configs): Bonsai was 5 of 6,
  +4.3 under phi4 and won from both seats on two motions. Inkling is 4 of 6,
  +5.0 and wins from both seats on one motion under each judge, a different
  motion for each judge. Six debates do not separate the two.

† **phi4:14b refused one ledger.** `healthcare-inkling-con`:
`claims[3] is not_checkable but cites 1 passage(s)`. That is the citation-rule
failure recorded in `MODEL-COVERAGE.md` and `probe/bonsai` round 3. The † score
is from `judge --no-fact-check` (`scores-nofc.json`). Separately, in
`morality-inkling-con`, phi4's fact-check listed **no claims for inkling's
side**.

## Inkling as judge: `analyze_judge.py`

Same inputs as Bonsai round 2: `--strict-json --no-thinking --budget 12000`,
inkling alone resident, `ollama stop` before each cold draw. Its judge calls
took 1–3 minutes each, against 3–13 minutes for Bonsai, and they returned about
3 chars/token. JSON is token-dense, so the hidden overhead there is unclear.

**Two of seven runs failed, both loudly with their reason (ADR-026):**

- gate `warm-1`: `side 1's rebuttal_effectiveness score is 16, outside 0-15`.
  The strict JSON schema constrains the shape, not the range.
- `healthcare-0.6b-pro`: `the reply scores 1 sides, and this debate has 2`.

**The fact-check passes ADR-031's "claims map to real turns", which Bonsai
failed.** Every claim on all five successful ledgers is filed at a spoken turn,
spread across opening, rebuttal and conclusion and over both sides. None is
filed at prep.

| transcript | inkling | phi4:14b | qwen3:8b | Bonsai |
|---|---|---|---|---|
| gate cold-1 | con 76/84, 31 claims: 23 / 0 / 3 / 5 | — | pro 97/95 (cold, 11 claims) | con 82/87 |
| gate cold-2 | con 79/82, 27 claims: 19 / 0 / 5 / 3 | | | |
| gate warm-2 | **pro** 79/77, 28 claims: 16 / 0 / 2 / 10 | — | pro 97/95 (warm, 20 claims) | |
| healthcare-0.6b-pro | failed | con 70/70 | con 77/90 | con 73/84 |
| healthcare-14b-pro | pro **66/24**, 33 claims: 9 / 0 / 11 / 13 | pro 82/68 | pro 91/86 | pro 83/60 |
| medicaid-14b-pro | pro 56/40, 26 claims: 3 / 0 / 23 / 0 | pro 79/68 | pro 84/70 | pro 79/62 |

(verdicts as supported / contradicted / unsupported / not_checkable)

- **It emits `not_checkable` readily**, which `qwen3:8b` never does. But it
  **never emits `contradicted`**: 0 on all five ledgers, including the gate,
  where qwen3:8b warm finds three cross-side contradictions. So it produces 3 of
  the 4 verdicts at most, never all four as phi4:14b does.
- **It is not stable across draws.** The seed is ignored, so every gate draw
  has a different ledger digest. The winner itself flipped: con, con, then pro
  on warm-2. Bonsai was byte-stable across all four draws. Inkling's cold/warm
  spread cannot be told apart from sampling noise, because the seed does
  nothing.
- **It scores harder than every other judge.** It agrees on the winner on both
  prep transcripts it completed, at much lower totals.
- **It caught a side switch the other judges scored normally.** On
  `healthcare-14b-pro`, inkling gave con 24/100, stating that con's turns
  "recycle the PRO's language" and end "endorsing universal care". The
  transcript bears that out: con's conclusion reads "Universal healthcare is not
  a strain—it's the solution to a broken system…". phi4:14b gave that side 68,
  qwen3:8b 86 and Bonsai 60. This is the same class of failure as the uncaught
  side switch in `probe/bonsai` round 1.

**Verdict as judge.** It is worth more as a *score-sheet* judge than any 24B+
model so far: it is fast, its audit is well-formed and turn-mapped, and it
caught a side switch. But it fails about 2 runs in 7 and does not reproduce, and
it has no `contradicted` channel. It is not a fact-check pick, and until 2 in 7
improves it is not a standing judge either. Nothing here measures whether its
scores track human judgement (OPEN-QUESTIONS 6).

## Files

| file | what |
|---|---|
| `Modelfile` | the `-16k` variant |
| `probe-rows.json` | `../bonsai/probe_server.py` rows |
| `probe_extra.py`, `probe-extra-rows.json`, `native-think-rows.txt` | where the thinking-off tokens go |
| `run_pilot.sh`, `run_batch.sh` | the exact runs. **`run_batch.sh`'s `exit=` column is wrong**: `$(basename …)` inside the `echo` resets `$?`, so it always reads 0. Failures are in each `.log`. `judge` itself returns 1: both failing replies were replayed from `raw/` through a stub server, and each exited 1 and wrote no score file; a good reply, replayed the same way as a control, exited 0 |
| `analyze_tokens.py` | completion tokens against returned chars, per reply |
| `analyze_debates.py`, `analyze_judge.py` | adapted from `../bonsai/`; scores via `../bonsai/analyze_scores.py --dir ~/debates/inkling` |
| `gate-inkling-*.json` | inkling's gate score files (`warm-1` failed, so there is no file) |
| `raw/` | every raw server payload and judge log, per run |
