# GOLDEN TESTS — fixed-protocol acceptance records

© Pavel Karliukou (Корлюков Павел Николаевич), 2026. Compiled: 2026-12-18.
Stand: [`pkarliukou/karliukou-double`](https://github.com/pkarliukou/karliukou-double)
(SCP4 / refal2c).
License: CC BY 4.0 — same as the research documents of `karliukou-double`
(see `LICENSE-POLICY.md`, area B).

> 🇷🇺 **Кратко по-русски:** архив фиксированных приёмочных протоколов —
> **11 тестов** с вердиктами. Принцип: принимает решение **байтовый оракул —
> программа, никогда не модель**. Каждый вердикт воспроизводим командами из
> §10. Числа даны с датами прогонов и честными границами; часть тестов
> выходит за пределы протокола `VERIFICATION.md` (см. §11). Код кейсов
> 1–4 лежит рядом в `cases/`.

**Principle.** Every number below comes from a byte-level oracle — a program,
never a model, decides acceptance (LLM judges score ~82% best-case; see rules
in [`AGENTS.md`](https://github.com/pkarliukou/karliukou-double/blob/main/AGENTS.md)).
Deterministic input → same verdict, provenance logged.

**Scope.** Fixed-protocol tests: the protocol is frozen, the verdicts are
re-executable (§10). Protocols of the NPE-JUDGE project are **deliberately
excluded** from this public archive (separate project, separate release).

**Conventions (our standard).**
- verdicts are exact ratios (`90/90`), never «passed» without a count;
- every speedup states its baseline and its honest boundary;
- energy is a 25 W/core model unless a RAPL measurement is cited
  (`bench/rapl/PROTOCOL.md`);
- reproduction commands are self-contained (§10).

---

## 1. Summary table

| # | Test | Judge / oracle | Verdict |
|---|---|---|---|
| 1 | XSLT Case 1 — XT-Speedo / XSLTMark, dual golden engines | libxslt + Saxon-HE 13 (byte-level) | **90/90 byte-level matches** |
| 2 | Lox Case C — 265-script suite vs jlox, 3 implementations | official `test/` suite (stdout+stderr+exit) | **239 / 0 / 15 / 556 byte-for-byte ×3** |
| 3 | Lox Case C — 10 benchmark programs (outputs) | byte-compare of printed outputs | **10/10 byte-exact** |
| 4 | DSL Case B — generator suites | byte-level suite runners | **10/10 + 5/5 + 30/30** |
| 5 | SCP4 residuals vs 2001 references (passes 1 & 2) | 2001 golden outputs (byte-for-byte) | **7/7 + 7/7 sizes (16–4096)** |
| 6 | TM family matrix (4 families, all judges) | 2001 refs + `bench/tm_interp.py` | **8/8 + 8/8 — ALL MATCHED** |
| 7 | Agent pipeline P4/P5 (4 families × n=8,16,32) | tier3 contract: byte-match vs all judges | **12/12 ACCEPTED** |
| 8 | tier3 — LLM candidate of direct C | verify 100% + speedup ≥ ×10 contract | **ACCEPTED, ×4861, 2 iterations** |
| 9 | MCP harness self-test | `mcp_selftest.py` | **18/18** |
| 10 | GitHub CI — verify | CI run on `karliukou-double` | **6/6** |
| 11 | Stand golden set (`bench/golden.py`) | byte-oracle manifest, 1000 pairs | **1,000 pairs (domain TMg), 0 mismatches** |

Code for tests **1–4** ships with this archive in `cases/`; tests **5–11**
run inside `karliukou-double` (commands in §10).

---

## 2. XSLT Case 1 — XT-Speedo (XSLTMark), 2026-12-16

External benchmark (Saxonica's
[XT-Speedo](https://github.com/Saxonica/XT-Speedo) / XSLTMark motifs) pushed
through the specialization stack (SCP4 supercompilation + refal2c codegen).
Protocol and commands: `cases/xt/CASE1_XSLT.md`, runner `cases/xt/run.sh`.

- **5 transformation styles × 6 input sizes × 3 execution variants = 90
  checks**, each verified byte-for-byte against **two independent golden
  engines** (libxslt and Saxon-HE 13) → **90/90**.
- Measured effect: stitching (data interpreter → stitched) **×1.1–1.5**;
  supercompilation into a residual **×1.2–2.2**; combined **×2.7–4.4**
  end-to-end.
- Residual vs lxml (copy/reverse, n=256): **1.5–2.3×**; select style 26× —
  honest profile attached, the select gap is fixable by rule indexing.
- Energy (25 W model), copy n=256: 0.0405 → 0.0151 kWh per million runs.

## 3. Lox Case C — craftinginterpreters (jlox)

Reference: [munificent/craftinginterpreters](https://github.com/munificent/craftinginterpreters)
(MIT; the `jlox` book implementation and its official `test/` suite).
Protocol and commands: `cases/lox/CASE_C_LOX.md`, runner `cases/lox/lox_run.sh`.

Semantics pinned empirically from jlox (reference identity of bound methods,
`init` returns `this`, `Foo == Foo`, zero-arg default init, `Double.toString`
without trailing `.0`, `-0` preserved, `NaN == NaN`, exact `[line N]`
diagnostics, exit codes 65/70/64). Three independent implementations:

1. Python mirror interpreter;
2. model interpreter on a term-rewriting substrate (Refal-2→C translator;
   environments, frames, closures, classes, mutable instances);
3. residual C program = first Futamura projection (specialize the substrate
   interpreter with a Lox program; AST interpretation folded away).

Each passes the official `test/` suite (265 scripts, `test.dart` protocol)
**byte-for-byte** on stdout+stderr+exit: **239 passed / 0 failed / 15
skipped, 556 expectations** — for all three. Benchmark outputs byte-exact on
**10/10** programs (self-printed timers excluded).

**Honest boundary** (wall clock, best-of-repeats): where the workload is
dynamic dispatch, the residual beats the interpreter (fib, trees, method_call
~1.4–1.6×); on value-runtime-heavy workloads the gain reverses (equality
1.8× slower, string_equality 2.9× slower) — first-order specialization
removes the AST-dispatch layer but not the value runtime. Largest residual
(string_equality: 42 MB of C, 12.4K matcher fragments) builds via multi-TU
compilation (44 translation units) — no single-TU ceiling.

## 4. DSL Case B — Langium / generators

Reference: [Langium](https://langium.org) arithmetics example (MIT).
Protocol and commands: `cases/dsl/CASE_B_DSL.md`, runner `cases/dsl/run.py`.

- mini-suites **10/10** and **5/5**, full suite **30/30** (byte-level).

## 5. SCP4 residuals vs 2001 references

Residuals of supercompiler passes 1/2 for the DoublePQ family, compiled by
refal2c and compared byte-for-byte with the 2001 golden outputs:

| residual | style | sizes n | result |
|---|---|---|---|
| `r_TMDoublePQ_2.ref` (pass 2) | content, entry `Gmst1` | 16, 32, 64, 256, 1024, 2048, 4096 | **7/7** |
| `r_TMDoublePQ.ref` (pass 1) | doc, entry `VT` | 16 … 4096 | **7/7** |

In reference `refgo` the same residuals do not go past n≈64 (OOM at 2 GB).

## 6. TM family matrix — ALL MATCHED

Four families (`TM` ≡ `TMDoublePQ`, `TMPQ`, `TMNPQ`, `TMNDoublePQ`), inputs
n=8/16 canonical 2001 (recovered by search, `bench/fam/inputs/`):

- pass-2 vs 2001 reference: **8/8**; pass-1 vs 2001 reference: **8/8**;
- `bench/tm_interp.py` oracle: TM & TMPQ 4/4 (N-families judged by pass-1).

## 7. Agent pipeline P4/P5

One command = full agent loop generate → build → verify (JUDGE) → bench,
specialized per family. Acceptance = tier3 contract: byte-match against **all
applicable** judges, any refusal = REJECTED. Demo `--all` (4 families ×
n=8,16,32): **12/12 ACCEPTED**.

## 8. tier3 — LLM candidate of direct code

Loop generate → check → repair (max 8 iterations), context pack
`tier3/context.md`, every iteration journaled to `tier3/log.jsonl`
(code SHA, generator model, verdicts, timings). Acceptance (strict): 100%
verify on 16,32,64,256,1024,2048 **and** geometric-mean speedup ≥ ×10 vs
fresh `gen_r2.c` on n=64,256,1024,2048. Result: **ACCEPTED in exactly 2
iterations** (REJECTED with a minimal counterexample → rework → ACCEPTED,
**×4861** vs base).

## 9. Harness & CI

- MCP server (`mcp_server.py`, stdio, zero deps) self-test: **18/18**.
- GitHub CI verify: **6/6**
  ([actions](https://github.com/pkarliukou/karliukou-double/actions)).

## 10. Reproduction

```bash
# SCP4 stand (from karliukou-double/; karliukou-legacy-archive cloned
# as a sibling — see VERIFICATION.md §2):
python3 bench/refal2c/agent_tool.py status
python3 bench/refal2c/agent_tool.py generate --ref result/TMDoublePQ/r_TMDoublePQ_2.ref \
        --entry Gmst1 --style content --out /tmp/ag_r2.c
python3 bench/refal2c/agent_tool.py build --src /tmp/ag_r2.c --out /tmp/ag_r2
python3 bench/refal2c/agent_tool.py verify --bin /tmp/ag_r2        # JUDGE
python3 bench/fam/matrix.py                                        # ALL MATCHED
python3 bench/pipeline.py --all                                    # 12/12
python3 bench/refal2c/mcp_selftest.py                              # 18/18
python3 bench/golden.py check --binary /tmp/ag_r2 \
        --manifest golden/manifest.jsonl                           # 1000 / 0

# Cases 1–4 (from this archive, cases/):
sh   cases/xt/run.sh          # XSLT: 90/90 vs libxslt + Saxon-HE
sh   cases/lox/lox_run.sh     # Lox: 265-script suite ×3
python3 cases/dsl/run.py      # DSL: 10/10 + 5/5 + 30/30
```

## 11. Relation to `VERIFICATION.md` (honest scope)

- Tests **5–7, 9–11** restate claims **C1–C4** of
  [VERIFICATION.md](https://github.com/pkarliukou/karliukou-double/blob/main/VERIFICATION.md)
  (Table 8 to the digit, byte-exact residuals, 2·n²+7, deterministic stand).
- Claim **C5** (full Tier B rerun of the 2001 pipeline on the original
  toolchain) is **not** part of this archive — it has its own protocol in
  `VERIFICATION.md` §3.
- Tests **1–4, 8** go **beyond** VERIFICATION.md: new domains (XSLT, Lox,
  DSL) with the same judge principle. They are evidence of the method
  generalizing, not of the 2002 replication itself.

**Provenance.** Verdicts compiled from runs dated 2026-12-16 … 2026-12-18
(the XSLT case is dated 2026-12-16 above); this document formats those runs
and does not re-execute them — §10 is the re-execution path.
