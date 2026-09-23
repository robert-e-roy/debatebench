# ADR-040: Judging Inside a Small Context Window

**Status:** Accepted — the two questions this ADR was raised to ask were
answered on 2026-09-23 and are folded into §Decision (rungs 2 and 3, and
§"Comparability is given up on purpose")
**Date:** 2026-09-22, accepted 2026-09-23
**Depends on:** ADR-003 (AFM's measured ceiling), ADR-013 (scoring aggregation
and the winner), ADR-014 §2 (prep is private), ADR-015 (the fact-check lives in
`judge`), ADR-032 (`response_format`), ADR-034 (a verdict is decided against
passages), ADR-037 (a run records what shaped its output), Hard Rule 3
**Does not amend:** ADR-013's dimensions or weights, ADR-015 §2's verdict
vocabulary. Both are unchanged; this is about what reaches the model in one
call, not about what is asked of it.

## Context — the judge is the only part that does not fit

The companion Mac app (`DebateStudio`, ADR-039) is meant to run on as many Macs
as possible, which means Apple Foundation Models must be a supported backend:
it is on every Apple-Intelligence-capable Mac, needs no download, and costs
nothing. **Debate quality scaling with model size is the user's call** — a
bigger model writes better speeches, and the user chooses whether to pay for it
in memory and time.

The judge is where that stops being a free choice, because AFM's session ceiling
is ~4,096 tokens covering instructions, prompt **and** completion (ADR-003
measured 3,843 total accepted and ~4,359 refused, arriving as HTTP 500 that is
indistinguishable from a guardrail refusal).

Measured 2026-09-22, on `debates/bad-faith/bad-faith-con/transcript.json` — an
8-turn debate with prep, the smallest interesting case:

| judge call | input | fits, with room to reply? |
|---|---|---|
| no-prep debate, scoring | ~1,650 tok | **yes**, ~2,400 left |
| no-prep debate, fact-check | ~1,845 tok | **yes** |
| prep debate, scoring | ~4,140 tok | no |
| prep debate, fact-check | ~4,320 tok | no |

So the plain path already fits AFM today and only prep runs overflow. Where the
prep payload goes:

| part of `render()` | tokens |
|---|---|
| the six speeches | 1,133 |
| **both sides' prep notes, as prose** | **1,585** |
| the retrieved passages | 741 |
| system prompt + scaffolding | ~670 |

**The speeches are not what overflows.** The notes prose is 43% of the rendered
payload, and it is the part whose necessity is least established: ADR-013 §4
defines `evidence_grounding` over whether a claim traces to a **passage**, and
the passages are recorded separately from the notes.

## Decision

**1. The judge fits itself to the window it has, by descending a ladder, and
never descends a rung it does not need.** Before a scoring or fact-check call,
`judge` estimates the payload against a configured context ceiling and takes the
highest rung that fits:

| rung | `judge_mode` | what it sends | calls |
|---|---|---|---|
| 1 | `single_call` | everything, exactly as today | 1 |
| 2 | `single_call_less_prep_notes` | drops the prep **notes prose**, keeps every passage | 1 |
| 3 | `chunked` | scoring: per dimension × side. fact-check: per turn | up to 10 / one per turn |

Rung 1 is byte-for-byte the instrument that produced every result in
`MODEL-COVERAGE`, `JUDGE-VALIDATION` and ADR-038, and a model with a large
window never leaves it.

**The rung is chosen per call, not per run**, because the two calls are not the
same size and do not fail together: measured here, scoring is ~4,140 tokens in
against the fact-check's ~4,320, they carry different system prompts (1,744
against 2,445 characters), and a 13-claim ledger needs more room to reply than
ten dimension justifications. Dropping the notes prose takes the **scoring**
call to ~2,311 tokens; the fact-check's rung-2 size is its own number, not that
one. So a run may legitimately score at rung 2 and audit at rung 3, and
`judge_mode` records **the rung of each call**, not one verdict for the file.
Taking the lower of the two would be simpler and is rejected: it would drop a
call to a rung it did not need, which is the thing clause 1 exists to prevent.

This is the load-bearing clause. If a lower rung became the universal path,
every judging result this project has recorded would describe an instrument no
longer in use, and `qwen3:8b`'s Tau-C would transfer to nothing.

**Rung 2 exists because dropping the notes prose is a fit strategy, not an
improvement** (decided 2026-09-23). Always dropping them would be simpler and
would spare AFM ten calls, but it would change what *every* judge sees, large
ones included, to buy a saving only small ones need. So the notes go only when
the payload will not otherwise fit, and a judge with room keeps reading them.

Rung 2 is cheap for the fact-check on the evidence available: in the
`bad-faith-con` run all **13 of 13** claims came from spoken turns and **none**
from a prep turn, so dropping the notes prose removed nothing the audit used.
That is one run, not a guarantee — a ledger that does cite a prep turn would
lose that claim at rung 2, and the audit would be quietly narrower. Worth a
check the first time rung 2 runs on a real transcript.

**2. The estimate is conservative and its arithmetic is recorded.** There is no
tokenizer in this package (ADR-008 keeps the dependency list at `httpx` and
PyYAML), so the estimate is characters ÷ 4, the ratio the measurements above
used. Against a ceiling that is itself approximate, and an overflow that arrives
as an unattributable HTTP 500, the fit test reserves room for the reply and
keeps a margin below the stated ceiling. Both numbers are config, not constants
buried in code.

**3. When it does not fit, the split is per dimension × side.** The five
dimensions are already scored independently — Hard Rule 3 requires it — so
splitting along that seam asks for exactly what is asked for today, in smaller
pieces, and blends nothing. Each dimension takes only the text it is defined
over:

| dimension | what one call sends | measured here |
|---|---|---|
| `clarity`, `argument_quality` | that side's speeches | ~620 / ~513 tok |
| `evidence_grounding` | that side's speeches + its passages | + ~370 tok |
| `steelman_fidelity`, `rebuttal_effectiveness` | the rebuttal pair, both sides | cross-side, not the whole debate |

**4. The fact-check chunks per turn, carrying both sides' ids.** Claims already
record their turn number and ADR-015's ledger is a list, so chunks concatenate
with no aggregation rule to invent. **Each chunk must carry every evidence id
from both sides** (ADR-034): sending only the speaker's would make
`contradicted` unreachable by construction, which is the failure `qwen3:14b`
already shows.

**5. Two things are explicitly rejected.** Scoring per turn and combining the
numbers — it needs an aggregation rule, and ADR-013 §3 already owns aggregation.
Summarising the debate before judging it — the fact-check audits claims against
recorded passages, and a summary destroys the verbatim text that makes a claim
checkable.

**6. The score file records which rung produced it.** A new `judge_mode` field
carrying the rung's name from the table above **for each call** — the scoring
call and the fact-check call separately, since clause 1 lets them differ — which
is a score-file `schema_version` bump **3 → 4**, with the reader still accepting
every earlier version, the same shape ADR-037 used. The transcript is untouched:
nothing here changes what a debate records.

## Comparability is given up on purpose

**A rung-2 or rung-3 score is not comparable to a rung-1 score, and that is
accepted** (decided 2026-09-23). Scoring `argument_quality` without the rebuttal
in context, or `evidence_grounding` without the notes that cite the passages, is
a different measurement, and no amount of care makes the numbers line up. The
alternative — refusing to judge at all on a small model — serves nobody, since
the app's purpose is to run on machines that have one.

So this is not filed as an open validation question. It is a known, recorded
property: **`judge_mode` is the field that stops two rungs being compared by
accident**, and any table that puts scores side by side must hold it constant,
exactly as `MODEL-COVERAGE` already holds load state constant. A cross-rung
comparison is not a weaker result; it is not a result.

What remains genuinely open is unchanged and lives elsewhere: whether a small
model judges *well* at any rung is OPEN-QUESTIONS 6's validation track, where
B5's and B6's accuracy questions already sit.

## Why `judge_mode` is recorded rather than merely documented

The user's judgement that model quality is their call is right for the
**debaters**: a small model's speech is prose, and a user reading it can see it
is thin. It does not carry to the **judge**, because a bad judge's output is a
number, and a number from a 3B model looks exactly like a number from a 14B one.
ADR-037 bumped two schemas over precisely this — `sources:` and `thinking`
shaped an output and were recorded nowhere. A chunked score compared against a
single-call score is that defect in a new place, and the fix is the same one:
record it in the artifact rather than trusting a filename or a memory.

## Consequences

- AFM becomes a usable judge for prep debates, which it is not today. Whether it
  is a *good* one is untouched by this ADR: no model below `qwen3:4b` has
  produced a usable ledger here, `qwen3:1.7b` returned a single claim, and AFM
  is a 3B 2-bit model. Fitting is not judging.
- Chunked judging costs more calls: up to 10 scoring calls plus one per turn for
  the fact-check, against 2 today. On AFM each is small and local; on a hosted
  backend it would matter.
- `DebateStudio` must open a **fresh session per chunk**. AFM's 4,096 covers the
  session's accumulated transcript, so a reused session overflows partway
  through however small each chunk is. The app should read
  `SystemLanguageModel.default.contextSize` rather than hardcode the number —
  OS 27 rebuilt the on-device model and its window is unverified here.
- ADR-032's `response_format` has a direct Swift equivalent in `@Generable`, so
  the constrained-reply result carries over.
- Implementation stays in this repo; `DebateStudio` ports settled CLI logic
  (ADR-002, "Language split"). Nothing is built in the Swift repo from here.

## What this ADR does not settle

- **Whether a small model judges well at any rung.** OPEN-QUESTIONS 6's
  validation track, unchanged by this ADR. Rung 3 makes AFM able to return a
  ledger; nothing here says it should be believed.
- **Where the ceiling and the margin are configured**, and whether they are read
  from the backend or stated by the user. An implementation question, but one
  worth answering in the open: AFM's window is not discoverable over
  `fm serve`, while `SystemLanguageModel.default.contextSize` gives it directly
  to the Swift app.
