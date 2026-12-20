# STITCHING — measured results

© Pavel Karliukou, 2026. Compiled: 2026-12-18. Stand:
[`pkarliukou/karliukou-double`](https://github.com/pkarliukou/karliukou-double).
License: CC BY 4.0 (research documents, `LICENSE-POLICY.md` area B).

> 🇷🇺 **Кратко по-русски:** «ститчинг» — режим `refal2c`, где match/build
> каждого клаузы компилируется в прямой C-код вместо интерпретации
> дескрипторных таблиц. Таблица замеров: ститчинг против дескрипторного
> пути, ручного C, Python и V8; энергия (модель 25 Вт); честная граница
> (разresentation, а не интерпретация) и трамплин против Θ(n²)-краха стека.

**Definition.** "Stitching" is the default code-generation mode of `refal2c`
(see [`bench/refal2c/README.md`](https://github.com/pkarliukou/karliukou-double/blob/main/bench/refal2c/README.md)):
the match and build of every clause are emitted as **direct C code**, instead
of interpreting descriptor tables (`PATS`/`BUILDS`, the `--generic` mode).
Stitching removes the interpretation layer from the generator itself. The
runtime stays identical (bump arena, interned names, GC compaction,
trampoline).

## 1. Benchmarks (warm medians, sandbox 2 cores / 1 GB RAM)

`bin input.xml --bench reps`, arena reset per repetition, same as manual C.

| n | stitched, µs | descriptor, µs | hand C, µs | × vs hand C | Python, µs | V8, µs |
|---|---|---|---|---|---|---|
| 16 | 55 | 73 | 4.1 | 13 | 440 | 130 |
| 32 | 172 | 317 | 9.7 | 18 | 630 | 720 |
| 64 | 580 | 1 102 | 31.6 | 18 | 1 560 | 530 |
| 256 | 9 008 | 22 034 | 353 | 26 | 18 750 | 6 470 |
| 1 024 | 395 027 | 640 903 | 4 914 | 80 | 303 400 | 83 490 |
| 2 048 | 1 747 130 | 2 649 373 | 33 181 | 53 | 1 195 530 | — |

Headlines:

- stitching vs descriptor path: **×1.3–2.4**;
- gap to hand-written C narrowed from **×32–120 to ×13–26** (in RAM-feasible
  sizes);
- vs the Python reference: up to **~8×** faster on small sizes (loses on
  large — see the honest boundary below);
- n≥1024 numbers are inflated by the sandbox RAM (the residual writes ~760 MB
  of nodes per run vs ~33 MB for hand C).

## 2. Energy (model 25 W/core; RAPL protocol in `bench/rapl/`)

- karliukou-double demo chain: **95 → 0.09 kWh per million** (×3777 steps).
- XSLT copy n=256: 0.0405 → 0.0151 kWh per million.

## 3. XSLT chain (Case 1, 2026-12-16)

Benchmark: [Saxonica XT-Speedo](https://github.com/Saxonica/XT-Speedo) /
XSLTMark motifs; dual golden engines (libxslt + Saxon-HE 13), 90/90 —
protocol in `GOLDEN_TESTS.md` §2.

- stitching (data interpreter → stitched): **×1.1–1.5**;
- supercompilation into residual: **×1.2–2.2**;
- combined end-to-end: **×2.7–4.4**;
- residual vs lxml (copy/reverse n=256): **1.5–2.3×**; select 26× (fixable
  by rule indexing).

## 4. Extreme point — tier3 direct C candidate

A candidate written by an LLM over the residual, judged mechanically:
**×4861** geometric mean vs base, ACCEPTED in 2 iterations (verify 100%).
Baseline and contract: `GOLDEN_TESTS.md` §8.

## 5. Honest boundary — representation, not interpretation

The residual builds **9–16 term nodes per machine step** (wrapper brackets
`((Nod ) …)`) vs **1–2 flat nodes** in hand C. That is the residual's *data
format*, not interpretation overhead. The next wave of closing the gap is
**"representation stitching"** — automatic specialization of the term format
under the task data (the insight hand C encoded manually).

## 6. Trampoline (D-wave)

Historically tail calls compiled as `call`+`ret`; per-step frames grew Θ(n²)
and n=2048 crashed the C stack. All residual functions were reduced to one
dispatcher `run_fn(int f, T *a)` with goto-transitions for tail calls: no C
stack growth on any call kind (immediate-call depth measured max 2), speed
neutral, n=2048/4096 pass byte-exact. Reference `refgo` runs the same
residual only to n≈64.
