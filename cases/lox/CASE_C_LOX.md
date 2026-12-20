# Case C — "Interpreter stands": Lox vs specialization

**Stand:** `karliukou-double` (substrate refal2c+), segment C
"Interpreter stands".
**Target:** `munificent/craftinginterpreters` (jlox, MIT) — the official
`test/` suite of 265 .lox scripts, protocol `tool/bin/test.dart`
(`// expect:`, `// Error`, `// expect runtime error:` + `[line N]`), oracle
— their jlox (Java). Meta-case: `benhoyt/loxlox` — Lox on Lox.
© Pavel Karliukou (Корлюков Павел Николаевич), 2026.
License: CC BY 4.0 — research documents, `LICENSE-POLICY.md` area B.

> 🇷🇺 Русская версия: [CASE_C_LOX.ru.md](CASE_C_LOX.ru.md)

## 1. Methodology (same as Cases 1 and B)

1. **Semantics pins** — empirical, from their jlox: `<fn NAME>` /
   `<native fn>`; bound method = reference identity
   (`foo.method == foo.method` → false); `Foo == Foo` → true; a class
   without init has arity 0; init returns `this`; `%s instance`;
   `Double.toString` without ".0"; NaN == NaN → true, +0 == −0 → false;
   errors `[line N] Error at 'tok': msg` / runtime `msg\n[line N]`;
   exit 65 (compile) / 70 (runtime) / 64 (usage); `-0` → "-0".
2. **Mirror** (`lox_py.py`, Python): a full tree-walking Lox
   (Scanner+Parser+Resolver+Interpreter, imitating jlox including
   reference identity of bound methods via `<Ftick>` uids).
   Pin: 239/0/15/556.
3. **Model interpreter** on the substrate (`lox_eval.ref`): input — AST
   terms (`lox_py.py --term`), the run is a machine value interpreter (the
   "environment+state" construction of Case B generalized to Lox dynamics:
   frames, closures, classes, iv instances, field mutation).
4. **Futamura-1 stitching** (`sew_lox.py`): interpreter + program →
   residual; AST interpretation folded away (direct code instead of
   Run/Ex, function bodies compiled as L-functions by qid);
   values/frames/dynamics — the stand's runtime
   (Def/NFr/GBind/Prune/…).
5. **Benchmarks** (`bench_bench.py`): their `test/benchmark/` 10 programs
   (fib, binary_trees, trees, method_call, properties, instantiation,
   invocation, zoo, equality, string_equality) on 4 executors
   (jlox / lox_py / loxeval / stitched), wall clock, min over repeats,
   outputs byte-compared.

## 2. What was checked (golden = their suite, byte-for-byte:
stdout+stderr+exit)

| Stand | Result |
|---|---|
| Mirror `lox_py.py` | **239/0/15/556** |
| Interpreter `lox_eval.ref` | **239/0/15/556** |
| Stitched residual `sew_lox.py` | **239/0/15/556** |

239 = passed, 0 = failed, 15 = skipped (`// nontest`), 556 = `// expect`
lines. Run: `run_suite.py --interp '…'` against a clone of
craftinginterpreters' `test/`.

## 3. Construction (M-lite + recv-slot)

- **Values**: numbers = substrate numbers (`java_num`: `%.17g`), strings,
  `bt/bf/nl`, `fv` (function: name, params, body-qid, closure, isinit,
  uid=`<Ftick>`, recv), `clv` (class: name, super, methods), **`iv`
  (instance: id, fields, class)** — the single field-owner node.
- **Field mutation**: `Fiset(iv, name, val) → state` (substrate builtin;
  mutation hits the original node — aliasing as in jlox).
- **Bound methods**: `fv.recv = (iv)` — the receiver travels with a copy
  of the function (`Gt3` rebuilds `fv` with recv); there is no `this`
  frame (M-lite): `Def 'this' recv` into the exec frame, RetI/init read
  `this` from there.
- **Constructors**: `CallC3` builds `iv` (`<Ftick>` id); init = bound call
  with recv = new iv; inheritance — methods via `FindMC` (super chain),
  `this` in a child method = the same `iv`
  (set_fields_from_base_class ✓).
- **Frames/environment**: `fr(fid, parent, binds)`, bind = `(bd nm val)`;
  the Prune family removes exec frames at call end (keep-frame for
  functions and classes — permanent). The quadratic cost of the old design
  (iv frames + keep) was eliminated by removing iv frames.
- **Name distances** (resolver): this-scopes create no frames → each
  crossed this-scope shifts the distance by 1 (`sdist` in the Resolver).

## 4. Measurements (test/benchmark, wall clock, min over repeats)

| Program | jlox | lox_py | loxeval | stitched | output = jlox |
|---|---|---|---|---|---|
| fib | 0.844 | 8.939 | 24.363 | 40.148 | ✓ |
| binary_trees | 2.141 | 26.661 | 86.754 | 145.762 | ✓ |
| trees | 2.057 | 17.100 | 223.592 | 319.196 | ✓ |
| method_call | 0.443 | 0.675 | 2.175 | 3.439 | ✓ |
| properties | 0.584 | 1.619 | 6.162 | 12.258 | ✓ |
| instantiation | 0.466 | 1.073 | 4.259 | 5.712 | ✓ |
| invocation | 0.415 | 0.821 | 4.000 | 7.765 | ✓ |
| zoo | 0.494 | 0.728 | 2.288 | 3.459 | ✓ |
| equality | 0.583 | 5.424 | 16.843 | 31.168 | ✓ |
| string_equality | 0.934 | 14.543 | 54.738 | 158.343 | ✓ |

Wall-clock seconds, min over repeats (jlox×3, stitched×3, lox_py/loxeval×1);
the stitched build warms up outside the measurement. Output check —
byte-for-byte against jlox (excluding timing lines): **10/10 programs
matched**; string_equality was built multi-TU (split_tu.py): the residual
is 42 MB of C (12.4K sfn fragments + PATS/BUILDS) split into 44 TUs of
~25K lines each; cc1 passes without OOM.

**Reading.** The model interpreter (loxeval) loses to jlox ×30–110
(substrate runtime cost); the stitched residual is usually faster than the
stand (fib ×1.6, trees ×1.4, method_call ×1.6) — removal of the AST
interpretation layer — but on comparison-heavy arrays the gain vanishes
and turns into a loss: equality is the stitched residual ×1.8 SLOWER than
the stand, string_equality ×2.9 slower and almost three times slower than
its own .ast stand (54.7 → 158.3 s) — matching costs grow with the length
of compared strings; the value runtime (hash comparison) dominates, not
dispatch. This is the honest boundary of Futamura-1 on this substrate:
specialization removes PROGRAM interpretation, not the weight of runtime
operations.

The single-TU ceiling is lifted: split_tu.py (multi-TU compilation — rt.h
+ core/pats/builds/tab/thunks + sfn chunks of ~25K lines) builds residuals
of any size; string_equality = 44 TUs, ~6 min build (all residuals cached
in sewcache).

## 5. Meta-case (loxlox)

`benhoyt/loxlox` — Lox written in Lox (methods, classes, strings): a load
of the same profile as the golden suite. A separate run was NOT performed:
loxlox uses native `getc`/`chr` (reading the target program from stdin),
which standard Lox lacks — an additive builtin patch of the substrate is
required, and generator changes bypass the sewcache, so the patch must be
followed by a full re-verification of the golden suite. The stand
construction needed by the meta-case (methods, classes, strings, bound
methods) is already confirmed by the golden suite of 265 scripts and the
triple byte-for-byte golden (lox_py = loxeval = stitched = jlox). The
loxlox run is filed as a separate ticket: getc/chr patch →
`rm -rf sewcache` → suite re-verification → run and record here.
