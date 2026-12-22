# golden_tests — archive of fixed-protocol acceptance records

[![CI](https://github.com/pkarliukou/golden-tests/actions/workflows/ci.yml/badge.svg)](https://github.com/pkarliukou/golden-tests/actions/workflows/ci.yml)

© Pavel Karliukou, 2026. Compiled 2026-12-18. **Language: English**
(Russian versions: `*.ru.md`).
License: code **Apache-2.0**, documents **CC BY 4.0** — see
[`LICENSE`](LICENSE) (Apache text), [`LICENSE-POLICY.md`](LICENSE-POLICY.md)
(area boundaries) and [`NOTICE`](NOTICE) (attribution).

> 🇷🇺 **Кратко по-русски:** архив фиксированных приёмочных протоколов:
> **11 тестов**, вердикты — точные отношения («90/90»), решает байтовый
> оракул-программа, никогда не модель. Внутри — документы, golden-данные и
> код кейсов 1–4 (`cases/`). Полный разбор и команды — в `GOLDEN_TESTS.md`.
> **Состояние:** CI зелёный (XSLT 90/90 + Lox 239/0/15/556 + внутренние
> ссылки; границы — в `.github/workflows/ci.yml`), лицензия Apache-2.0.

## Contents

| Path | What |
|---|---|
| `GOLDEN_TESTS.md` | All fixed-protocol records with verdicts, judges, honest boundaries and reproduction steps |
| `STITCHING.md` | Stitching (direct-C codegen) — definition and measured results |
| `LICENSE` / `LICENSE-POLICY.md` / `NOTICE` | Apache-2.0 text, three-area policy (code / documents / third-party), attribution |
| `cases/xt/` | Test 1 code: XSLT pipeline (XT-Speedo/XSLTMark motifs), runner `run.sh`, dossier `CASE1_XSLT.md` (+ `.ru.md`) |
| `cases/lox/` | Tests 2–3 code: three Lox implementations + official 265-script suite, dossier `CASE_C_LOX.md` (+ `.ru.md`) |
| `cases/dsl/` | Test 4 code: Langium-arithmetics generators, runner `run.py`, dossier `CASE_B_DSL.md` (+ `.ru.md`) |
| `data/s2_*.xml` | SCP4 family golden outputs (2001 references, n=2…2048) |

Tests 5–11 run inside [`karliukou-double`](https://github.com/pkarliukou/karliukou-double)
(commands in `GOLDEN_TESTS.md` §10). The cases also need `refal2c.py` from
that stand — clone it next to this archive.

## Continuous integration

Every push runs the CI judge (see `.github/workflows/ci.yml`): the XSLT
golden matrix (**90/90**), the official Lox suite on the mirror
(**239 passed / 0 failed / 15 skipped / 556 expectations**) and internal
markdown-link checks. Honest boundaries: the DSL live-CLI matrix and the
Lox substrate builds (`loxeval`, stitched residual) run manually per the
case dossiers; stand tests 5–11 are judged by the `karliukou-double` CI.

## Judge principle

Acceptance is decided by a **byte-level oracle — a program, never a model**.
Expected outputs come only from the oracle; provenance is logged (prompt,
model, iterations, verify verdict). Speedups always name their baseline;
energy is a 25 W/core model unless a RAPL measurement is cited.

## Scope

Fixed-protocol tests: protocols are frozen, verdicts are re-executable.
Protocols of the NPE-JUDGE project are **deliberately excluded** from this
public archive (separate project, separate release).

## Third-party materials

Saxon-HE 13 (MPL-2.0; fetched on demand by `cases/xt/fetch_saxon.sh` — notices
ship with the distribution), XT-Speedo/XSLTMark
motifs (Saxonica), the official Lox test suite and benchmarks
(munificent/craftinginterpreters, MIT), loxlox (Ben Hoyt, MIT), Langium
arithmetics example (Eclipse Langium, MIT). Full terms: `LICENSE-POLICY.md`
area C.

## Consulting & contact

The verification methodology behind these suites (golden oracles, dual-run
equivalence, bench cross-checks) is available as a fixed-fee service —
specialization audits, equivalence migrations, AI-code acceptance harnesses.
Open an issue in the stand repository
(<https://github.com/pkarliukou/karliukou-double>) or reach out at
<https://github.com/pkarliukou>: first step is a free 20-minute triage call.

## Links

- Stand: https://github.com/pkarliukou/karliukou-double
- Independent-verification protocol: https://github.com/pkarliukou/karliukou-double/blob/main/VERIFICATION.md
- Legacy sources (2000–2001): https://github.com/pkarliukou/karliukou-legacy-archive
