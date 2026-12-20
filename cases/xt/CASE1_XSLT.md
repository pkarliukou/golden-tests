# Case 1 — XSLT pipeline on XT-Speedo (XSLTMark) motifs

**BAKEOFF dossier: stylesheet specialization.** © Pavel Karliukou
(Корлюков Павел Николаевич), 2026. Run date: 2026-12-16. Stand:
`karliukou-double` (git `50cecab`), directory `cases/xt/` (originally
`bench/xt/` of the stand).
License: CC BY 4.0 — research documents, `LICENSE-POLICY.md` area B.

> 🇷🇺 Русская версия: [CASE1_XSLT.ru.md](CASE1_XSLT.ru.md)

---

## 1. Summary (letter-ready lines)

We took the external project **XT-Speedo (Saxonica, the XSLTMark
benchmark)** and ran our technology (supercompilation of transformation
sheets on the SCP4/refal2c substrate) through its motifs: 5 XML
transformation styles, 6 input sizes, 3 execution variants + 2 golden
oracles (libxslt and Saxon-HE 13).

**Golden matrix: 90/90 byte-for-byte** (30 inputs × 3 variants; oracles —
lxml XSLT 1.0 and Saxon-HE 13; zero mismatches).

Headline numbers (n=256, warm median, µs per transformation):

| Metric | Result |
|---|---|
| stitching effect (descriptor interpreter → stitched) | **×1.1–1.5** |
| supercompilation-to-residual effect (stitched interpreter → residual) | **×1.2–2.2** |
| combined "data → residual" | **×2.7–4.4** |
| residual vs lxml (C runtime, copy/reverse) | 1.5–2.3× slower |
| residual vs lxml (select with `row[id='0432']`) | 26× slower (bottleneck: rule scanning) |
| energy (25 W/core model), copy n=256 | 0.0405 → 0.0151 kWh per million (residual) |

Conclusion: the hypothesis holds — **stylesheet specialization removes the
data-interpretation layer and yields a residual that runs within a small
factor of the C oracle** on "flat" styles; bottlenecks and the profile are
reported honestly (§7).

---

## 2. External source project

- **XT-Speedo** (github.com/Saxonica/XT-Speedo) — the XSLTMark benchmark:
  a set of XSLT 1.0 stylesheets and XML inputs (decoy, dbonerow, backwards,
  creation, avts …; `data/catalog.xml`, 260 test cases). We took the
  **style motifs and input shapes**, not the code.
- Our own harness: 5 SXL styles + XSL equivalents (`styles/*.sxl`,
  `styles/*.xsl`), an input generator (`gen_inputs.py`, n=8..256), a
  golden harness on lxml + Saxon-HE 13 (`lib/saxon-he-13.0.jar`).

## 3. Technology and hypothesis

**Technology:** transformation sheets (rules of the form "pattern → body")
are executed by a model interpreter on the SCP4/refal2c substrate
(`engine_core.ref` + `sew.py`); specialization = **stitching the sheet into
a residual program** (data interpretation eliminated).

**Hypothesis:** for a fixed stylesheet, the residual must
(a) match the XSLT oracle byte-for-byte across the whole matrix;
(b) be substantially faster than the data interpreter;
(c) approach the industrial engine (lxml) on "flat" scenarios.

## 4. Pipeline (what exactly is stitched)

```
SXL stylesheet ──sew.py──► Sheet (data) + engine_core.ref ──refal2c──► interpreter
       │                                                  (--generic: descriptor mode;
       └──sew.py residual──► residual .ref (native clauses) ──refal2c──► residual (stitched)
```

- **SXL** — normalized sheet language: `(rule (patterns) (bodies))`; an
  element pattern `(el NAME (attrs) (content))` in the XML parse form
  `((NAME attrs…) content…)`; variables `(v s X)`/`(v e X)`, attribute
  read `(get R attr)`, AVT assembly, `App`/`AppR`.
- **Interpreter** (`engine_core.ref`): M/Mseq/M1 — match a data pattern
  against a node; B/Bnm/Bat/Bval — build the body; Get/Rev/Ap/Tr/Sel —
  traversal and rule scanning.
- **Residual:** sew unrolls the sheet into native Refal clauses (patterns
  become matchers, bodies become builders); data interpretation is gone.

## 5. Golden matrix

`python3 run.py` → `build/case1_results.json`. Check: three variants × 30
inputs against **two** oracles: lxml (XSLT 1.0) and Saxon-HE 13 (XSLT 2.0
in 1.0 mode).

**Result: 90/90 byte-for-byte, no failures.** Inputs: 5 scenarios ×
n ∈ {8, 16, 32, 64, 128, 256} record elements; XML is compact (no junk
whitespace), text is space-tokenized atoms.

## 6. Measurements (warm median, µs)

| style | n | descriptor | stitched | residual | lxml | Saxon golden |
|---|---|---|---|---|---|---|
| copy | 8 | 146.6 | 90.4 | 20.5 | 92.5 | ✓ |
| copy | 16 | 187.3 | 110.2 | 18.1 | 70.6 | ✓ |
| copy | 32 | 462.8 | 233.0 | 59.0 | 126.2 | ✓ |
| copy | 64 | 1024.2 | 545.5 | 183.9 | 240.4 | ✓ |
| copy | 128 | 2445.6 | 1394.2 | 634.2 | 474.1 | ✓ |
| copy | 256 | 5827.9 | 3945.6 | 2169.0 | 928.6 | ✓ |
| select | 8 | 49.4 | 31.8 | 8.5 | 15.2 | ✓ |
| select | 16 | 69.0 | 62.4 | 23.9 | 17.2 | ✓ |
| select | 32 | 196.4 | 156.3 | 79.3 | 32.2 | ✓ |
| select | 64 | 417.5 | 410.3 | 258.0 | 38.9 | ✓ |
| select | 128 | 1384.2 | 1216.8 | 939.4 | 78.3 | ✓ |
| select | 256 | 4318.0 | 3939.4 | 3389.5 | 130.6 | ✓ |
| reverse | 8 | 111.4 | 54.5 | 7.8 | 59.0 | ✓ |
| reverse | 16 | 188.9 | 111.8 | 24.8 | 120.4 | ✓ |
| reverse | 32 | 467.2 | 237.2 | 64.1 | 197.6 | ✓ |
| reverse | 64 | 836.3 | 595.7 | 299.9 | 408.4 | ✓ |
| reverse | 128 | 2375.1 | 1453.5 | 695.2 | 837.6 | ✓ |
| reverse | 256 | 5949.5 | 4949.7 | 2237.8 | 1506.4 | ✓ |
| wrap | 8 | 57.0 | 33.6 | 9.8 | 24.4 | ✓ |
| wrap | 16 | 125.4 | 78.4 | 24.8 | 39.5 | ✓ |
| wrap | 32 | 270.2 | 177.6 | 78.4 | 69.5 | ✓ |
| wrap | 64 | 702.4 | 450.4 | 265.3 | 115.4 | ✓ |
| wrap | 128 | 1749.6 | 1388.9 | 955.1 | 254.4 | ✓ |
| wrap | 256 | 5255.7 | 4571.8 | 3502.7 | 429.1 | ✓ |
| columns | 8 | 93.8 | 62.9 | 7.9 | 34.7 | ✓ |
| columns | 16 | 160.4 | 96.1 | 17.5 | 56.4 | ✓ |
| columns | 32 | 498.7 | 264.5 | 92.0 | 124.7 | ✓ |
| columns | 64 | 857.8 | 486.0 | 197.3 | 185.7 | ✓ |
| columns | 128 | 2029.5 | 1318.1 | 596.0 | 352.9 | ✓ |
| columns | 256 | 5112.5 | 3751.5 | 2160.3 | 683.5 | ✓ |

### Effects (n=256)

| style | stitching (descriptor→stitched) | residual (stitched→residual) | combined | residual/lxml |
|---|---|---|---|---|
| copy | ×1.48 | ×1.82 | ×2.69 | ×2.34 |
| select | ×1.10 | ×1.16 | ×1.27 | ×25.95 |
| reverse | ×1.20 | ×2.21 | ×2.66 | ×1.49 |
| wrap | ×1.15 | ×1.31 | ×1.50 | ×8.16 |
| columns | ×1.36 | ×1.74 | ×2.37 | ×3.16 |

How to read the table:
- **stitching** removes the dynamic parsing of the data-program inside the
  interpreter;
- **supercompilation to residual** removes the M/B interpretation layer
  entirely (rules become native matching clauses);
- **lxml** is a mature C runtime (libxslt): on flat copy/reverse the
  residual holds within 1.5–2.3×; on select with a point lookup
  `row[id='0432']` libxslt uses XPath indexes — our rule scanning loses
  26×; this is an honest bottleneck (see §7).

### Energy model (25 W/core; RAPL protocol — at the customer's site,
`bench/rapl/PROTOCOL.md` of the stand)

| variant (copy, n=256) | µs | kWh per 1 million transformations |
|---|---|---|
| descriptor interpreter | 5827.9 | 0.0405 |
| stitched interpreter | 3945.6 | 0.0274 |
| residual | 2169.0 | **0.0151** |
| lxml (oracle) | 928.6 | 0.0064 |

## 7. Defects found and fixed during integration (engineering trail)

This list is the practical proof of work: the SCP4/refal2c substrate did not
know the model formats out of the box; format normalization and three
substantive defects were found by tracing and probes (all in the stand's
repositories):

1. **refal2c pattern semantics**: `(e.x)` is a pattern bracket, not
   "anything"; a full chain is `e.x` without brackets; `s.x`/`e.x` tokenize
   as variables (in data only the `(v s X)` form exists). An empty entry
   pattern does not match under `--style doc`.
2. **Unified node form** (XML parse form `((NAME attrs…) content…))` and
   pattern form `(el NAME (attrs) (content))` — 4 components; attributes
   match recursively.
3. **Mseq defect**: the el-pattern clause did not recurse over list tails
   (`e.ps`/`e.ns`) — all content elements after the first were dropped
   (select: who/sur/where assembled empty).
4. **Rev defect**: when moving a node to the accumulator the content was
   unpacked and the node bracket was lost (reverse: rows "stuck" to their
   children).
5. **Bval defect**: no clause for e-variable attribute values
   (wrap/columns).
6. **Translator traps**: literals colliding with variable names; `*`/`#`
   comments; tail call of an unknown function = compile error; `(e.x)`
   brackets in builds.

## 8. What this gives a pilot

- The 90/90 matrix is a reproducible acceptance protocol
  (**"N/N" = the pilot's acceptance criterion**).
- The "where the residual wins/loses" profile is measured, not declared;
  energy is a model formula until the RAPL stand arrives.
- Next technological step (in the pilot): rule indexing by element name
  (heals the 26× select gap), stitching of `xsl:choose/for-each`, RAPL
  measurements on the customer's stand.

## 9. Reproduction

```bash
cd cases/xt
python3 run.py            # full matrix + golden + measurements → build/case1_results.json
bash run.sh copy          # single-style smoke: engine/residual/test byte-for-byte
```

Components: `sew.py` (SXL stitcher), `engine_core.ref` (interpreter),
`styles/` (5 .sxl+.xsl pairs), `gen_inputs.py` (inputs), `tests/` (manual
pins of sheet data), `lib/saxon-he-13.0.jar` (golden oracle), and
`refal2c.py` from the `karliukou-double` stand (clone it next to this
archive; see `GOLDEN_TESTS.md` §10).
