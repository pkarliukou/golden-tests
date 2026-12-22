golden-tests — License policy / Политика лицензирования
========================================================

Copyright © 2026 Pavel Karliukou (Корлюков Павел Николаевич).

This archive consists of three areas with different legal regimes. The full
Apache License 2.0 text for area A is in the file `LICENSE`; attribution is
in `NOTICE`.

--------------------------------------------------------------------------------
Area A. Code — Apache License, Version 2.0
--------------------------------------------------------------------------------

Scope: the software code of this archive, including but not limited to:

    cases/xt/      (run.py, run.sh, sew.py, gen_inputs.py, engine_core.ref,
                    styles/*.sxl, tests/)
    cases/lox/     (lox_py.py, lox_eval.ref, sew_lox.py, run_suite.py,
                    bench_bench.py, build_*.py, dev/)
    cases/dsl/     (calc_parse.py, calc_eval.ref, sew_calc.py, gen_progs.py,
                    run.py, numtest*, golden/check.sh)
    data/          (generator scripts and manifests, where present)

For these materials the terms of the Apache License, Version 2.0 apply in
full (file `LICENSE`), including the explicit patent grant (section 3).

--------------------------------------------------------------------------------
Area B. Research documents — CC BY 4.0
--------------------------------------------------------------------------------

Scope: research and technical documents of this archive, including but not
limited to:

    README.md, GOLDEN_TESTS.md, STITCHING.md,
    cases/xt/CASE1_XSLT.md, cases/lox/CASE_C_LOX.md,
    cases/dsl/CASE_B_DSL.md and their .ru.md counterparts

The copyright holder grants the Creative Commons Attribution 4.0
International license (CC BY 4.0):

    https://creativecommons.org/licenses/by/4.0/

Summary (does not replace the legal text): you may copy, adapt and
distribute these documents freely, including commercially, provided you
credit the author (Pavel Karliukou, 2026), link to the license and note
any changes.

--------------------------------------------------------------------------------
Area C. Third-party materials — NOT covered by areas A and B
--------------------------------------------------------------------------------

The following materials appear in this archive and remain under the terms
of their respective licenses and the rights of their holders:

  1. Saxon-HE 13 (saxon-he-13.0.jar et al.) — Saxonica Ltd.,
     Mozilla Public License 2.0; NOT bundled in this repository — fetched
     on demand by `cases/xt/fetch_saxon.sh` (pinned SHA-256) into
     `cases/xt/lib/` (ignored); notices ship with that distribution.
  2. XSLT benchmark material by motif — Saxonica XT-Speedo / XSLTMark
     (https://github.com/Saxonica/XT-Speedo): style motifs and input shapes
     were used; the stylesheet and input files here are original
     reimplementations, not copies of their code.
  3. Official Lox test suite (`test/` scripts, `// expect:` protocol) and
     benchmark programs — munificent/craftinginterpreters (MIT),
     https://github.com/munificent/craftinginterpreters.
  4. Lox-on-Lox meta-case reference — benhoyt/loxlox (MIT).
  5. Langium arithmetics example (grammar, CLI behaviour) —
     eclipse-langium/langium (MIT), https://langium.org.
  6. Outputs of third-party CLIs and engines used as golden oracles
     (lxml/libxslt, Saxon-HE, jlox, Langium CLI) — © their authors;
     used here only as byte-level references.

Questions about area C go through GitHub Issues of this repository. If a
holder grants redistribution permission, the corresponding materials will
be moved to area A or B by a separate commit with a note.

--------------------------------------------------------------------------------
Commercial use
--------------------------------------------------------------------------------

Areas A and B are open licenses; commercial use of the code and research
documents is permitted without additional permission, subject to their
terms. Commercial support, pilots and exclusive agreements are arranged
separately via GitHub Issues of this repository.
