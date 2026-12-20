# Case B — "DSL frameworks": Langium Arithmetics vs specialization

**Stand:** `karliukou-double` (substrate refal2c+), branch `main`.
**Target:** `eclipse-langium/langium`, examples/arithmetics (MIT) — the
reference Langium DSL pipeline: grammar → CST → linking → validator →
evaluator (CLI `eval file.calc`); the golden oracle is their CLI output
(Node 22.14.0), byte-for-byte (stdout+stderr+exit).
© Pavel Karliukou (Корлюков Павел Николаевич), 2026.
License: CC BY 4.0 — research documents, `LICENSE-POLICY.md` area B.

> 🇷🇺 Русская версия: [CASE_B_DSL.ru.md](CASE_B_DSL.ru.md)

## 1. Methodology (same as Case 1)

1. **Semantics pins** — empirical, from their CLI: precedence
   `% > ^ > *|/ > +|-`, everything left-associative; names/keywords are
   case-insensitive; context is sequential (forward reference =
   `undefined`); a binary with undefined on the right returns the left
   operand, on the left → NaN; numbers follow JS `Number::toString`.
2. **Model interpreter** on the stand's substrate (`calc_eval.ref`,
   14 functions): input — AST terms (`--input term`), the run is their
   evaluator plus the validation loop (`calc_parse.py`: 10/10 golden
   diagnostics).
3. **Futamura-1 stitching** (`sew_calc.py`): interpreter + program →
   residual; interpretation folded away (parse/context/rule scanning);
   `defc` values become stitch constants, evaluation arithmetic stays
   LIVE; `--fold` — the ceiling (everything computed at stitch time).
4. **Measurements** (`run.py`): 5 families × 6 sizes (8..256
   computations) = 30 programs + a 5-case error tier. Variants:
   `engine-generic`, `engine-stitch`, `residual`, `residual-fold`.
   Results: `build/caseB_results.json`.

## 2. What was checked (golden = their CLI output)

| Loop | Result |
|---|---|
| Front-end `calc_parse.py` (eval/`--check`) | **10/10 byte-for-byte** (example, recursions, prec, kw, paren, dup, t1_div0, t2_arity, t3_unknown, t4_fwd) |
| Interpreter `calc_eval.ref` (generic and stitch) | **5/5 byte-for-byte** (example + prec, kw, paren, t4_fwd) |
| Residual (both stitch modes) | **30/30 + probes — byte-for-byte** (control built into run.py) |
| Error tier (recursions, div0, arity, unknown, dup) | **5/5 OK** (diagnostics = their CLI) |

Special pins: recursion is forbidden by their validator (6 messages, in
their BFS traversal order); dynamic division by zero outside the validator
loop is excluded; `def f():` is a syntax error (constants without
parentheses); the `module X` header has no `;`.

## 3. Measurements (30 programs; µs/iteration, warm `--bench`,
in-process)

| Metric | Median | Range |
|---|---|---|
| Stitching (residual / stitch engine) | **×2.33** | 0.91–3.95 |
| — without the deep family (structure: defs/calls) | **×2.59** | — |
| — deep family (pure arithmetic) | ×1.33 | 0.91–1.8 |
| Full folding (`--fold` / stitch engine) | **×28** | 13–126 |
| generic / stitch | 1.068 | — |
| Their CLI (Node, full pipeline, minus startup) | 835 ms | 766–965 |
| Their CLI / our engine | ×689 | — |
| Their CLI / residual | ×1458 | — |

**Reading.** Stitching removes the interpretation layer: ×2.3–2.6 where the
program has structure (definitions, calls, context scanning); on pure
nested arithmetic (deep) the gain is small (×1.3) — interpretation no
longer dominates there; this is the honest boundary of the method. Full
folding is the ceiling (×13–126). The ratios to their CLI compare their
full pipeline (CST parsing + linking + validation + eval, Chevrotain
tooling) against our in-process measurements; the loops differ, the
comparison is indicative.

## 4. Execution composition (cases/dsl/)

- `calc_parse.py` — front-end: tokenizer/parser/JS numbers/interpreter/
  validator/AST-term emitter; modes eval | `--check` | `--term` | `--json`.
- `calc_eval.ref` — model interpreter on the substrate (14 functions).
- `sew_calc.py` — specializer (residual; `--fold` — ceiling).
- `gen_progs.py` + `progs/` — benchmark corpus (5 families × 6 sizes).
- `run.py` + `build/caseB_results.json` — measurement matrix and results.
- `golden/` — probes and pinned outputs of their CLI
  (stdout+stderr+exit).
- Case 1 lives in `cases/xt/` (90/90 golden; `CASE1_XSLT.md`);
  the substrate is `refal2c/` of the `karliukou-double` stand (NUM,
  `--input term`, built-in arithmetics, `--bench`).

## 5. What this proves (for outreach)

The stand's contract survived a SECOND domain (not the XML run of Case 1,
but a full DSL pipeline with linking, validation and recursive analysis):
same substrate, same method (pins → model → stitching → measurements),
specialization yields a stable win on structural programs and a
predictable ceiling on numeric ones. Pilot for a DSL pipeline: porting a
target framework's evaluator+validator onto the stand's contract +
specialization under the customer's language.
