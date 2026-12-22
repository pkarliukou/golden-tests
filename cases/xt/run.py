#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
run.py — Кейс 1 «XSLT-конвейер по мотивам XT-Speedo»: полный цикл.

1) входы (gen_inputs.py); 2) шитьё (sew.py: интерпретатор / остаток);
3) refal2c -> C -> бинарь (3 варианта на стиль: интерпретатор-дескрипторный,
интерпретатор-сшитый, остаток-сшитый); 4) ЗОЛОТАЯ матрица байт-равенства
(libxslt + Saxon если есть jar); 5) warm µs + кВт·ч/млн (модель 25 Вт).
© Корлюков Павел Николаевич (Pavel Karliukou), 2026.
"""
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
STAND = os.path.dirname(os.path.dirname(HERE))
REFAL2C = os.path.join(STAND, "bench", "refal2c", "refal2c.py")
BUILD = os.path.join(HERE, "build")
INPUTS = os.path.join(HERE, "inputs")
STYLES = ["copy", "select", "reverse", "wrap", "columns"]
SIZES = [8, 16, 32, 64, 128, 256]
def _saxon_jars():
    """E3: Saxon-HE is fetched on demand (lib/ ignored), never bundled.
    Prefer the main jar deterministically (listdir order is arbitrary and
    saxon-he-xqj-*.jar must not shadow it)."""
    lib = os.path.join(HERE, "lib")
    if not os.path.isdir(lib):
        return []
    main_jar = os.path.join(lib, "saxon-he-13.0.jar")
    if os.path.isfile(main_jar):
        return [main_jar]
    return sorted(os.path.join(lib, f) for f in os.listdir(lib) if f.endswith(".jar"))


def ensure_saxon():
    """Fetch the Saxon distribution on first use (best effort: the golden
    matrix runs on lxml alone when Saxon is unavailable)."""
    if os.path.isfile(os.path.join(HERE, "lib", "saxon-he-13.0.jar")):
        return
    fetch = os.path.join(HERE, "fetch_saxon.sh")
    print("Saxon not found in lib/; fetching on demand (fetch_saxon.sh)…", flush=True)
    try:
        r = subprocess.run(["sh", fetch], capture_output=True, text=True, timeout=600)
        if r.returncode != 0:
            print("fetch_saxon failed (Saxon golden will be skipped): " + r.stderr[-500:], flush=True)
    except Exception as e:  # network down etc. — lxml golden still runs
        print(f"fetch_saxon failed (Saxon golden will be skipped): {e}", flush=True)


SAXON_JARS = _saxon_jars()
REPS = {8: 100, 16: 50, 32: 30, 64: 20, 128: 10, 256: 5}


def sh(cmd, **kw):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=1200, **kw)


def norm(b):
    return b.rstrip()


def build_all():
    os.makedirs(BUILD, exist_ok=True)
    ok = True
    for style in STYLES:
        sxl = os.path.join(HERE, "styles", style + ".sxl")
        refs = {}
        for mode in ("engine", "residual"):
            ref = os.path.join(BUILD, "%s.%s.ref" % (style, mode))
            sew = sh("python3 %s %s %s" % (os.path.join(HERE, "sew.py"), mode, sxl))
            if sew.returncode != 0:
                print("sew FAIL", style, mode, sew.stderr[:400]); ok = False; continue
            with open(ref, "w") as f:
                f.write(sew.stdout)
            refs[mode] = ref
        # три бинаря: интерпретатор в двух кодогенерациях + остаток
        for var, src_mode, extra in (("engine-generic", "engine", " --generic"),
                                     ("engine-stitch", "engine", ""),
                                     ("residual", "residual", "")):
            if src_mode not in refs:
                continue
            c = os.path.join(BUILD, "%s.%s.c" % (style, var))
            bin_ = os.path.join(BUILD, "%s.%s" % (style, var))
            gen = sh("python3 %s %s --entry Go --style doc%s > %s"
                     % (REFAL2C, refs[src_mode], extra, c))
            if gen.returncode != 0:
                print("refal2c FAIL", style, var, gen.stderr[:400]); ok = False; continue
            cc = sh("gcc -O2 -o %s %s -lpthread -lm" % (bin_, c))
            if cc.returncode != 0:
                print("gcc FAIL", style, var, cc.stderr[:400]); ok = False
    return ok


def run_bin(bin_, inp):
    r = sh("%s %s" % (bin_, inp))
    return r.stdout.encode()


def bench_bin(bin_, inp, n):
    reps = max(3, REPS[n] // (5 if "residual" in bin_ else 1))
    r = sh("%s %s --bench %d" % (bin_, inp, reps))
    m = re.search(r"median~([\d.]+) us\s+best ([\d.]+) us", r.stderr)
    return float(m.group(1)) if m else None


def lxml_golden(style, inp):
    from lxml import etree
    xslt = etree.XSLT(etree.parse(os.path.join(HERE, "styles", style + ".xsl")))
    out = str(xslt(etree.parse(inp)))
    return out.encode()


def lxml_bench(style, inp, n):
    from lxml import etree
    xslt = etree.XSLT(etree.parse(os.path.join(HERE, "styles", style + ".xsl")))
    doc = etree.parse(inp)
    reps = max(10, REPS[n])
    t0 = time.perf_counter()
    for _ in range(reps):
        xslt(doc)
    return (time.perf_counter() - t0) / reps * 1e6


def saxon_golden(style, inp):
    if not SAXON_JARS:
        return None
    jar = SAXON_JARS[0]
    r = sh("java -cp %s net.sf.saxon.Transform -s:%s -xsl:%s"
           % (jar, inp, os.path.join(HERE, "styles", style + ".xsl")))
    return r.stdout.encode() if r.returncode == 0 else None


def main():
    global SAXON_JARS
    ensure_saxon()
    SAXON_JARS = _saxon_jars()
    sh("python3 %s" % os.path.join(HERE, "gen_inputs.py"))
    if not build_all():
        print("СБОРКА НЕ ПРОШЛА"); sys.exit(1)
    results = {"styles": {}, "golden": {"total": 0, "pass": 0, "fail": []}}
    for style in STYLES:
        res = {}
        for n in SIZES:
            inp = os.path.join(INPUTS, "%s_%d.xml" % (style, n))
            gold = norm(lxml_golden(style, inp))
            row = {"golden_lxml": True, "checks": {}}
            results["golden"]["total"] += 1
            sg = saxon_golden(style, inp)
            if sg is not None and norm(sg) != gold:
                row["golden_saxon"] = False
                results["golden"]["fail"].append((style, n, "saxon!=lxml"))
            else:
                row["golden_saxon"] = (sg is not None) if sg is not None else None
            for var in ("engine-generic", "engine-stitch", "residual"):
                bin_ = os.path.join(BUILD, "%s.%s" % (style, var))
                out = norm(run_bin(bin_, inp))
                good = out == gold
                row["checks"][var] = good
                if good:
                    results["golden"]["pass"] += 1
                else:
                    results["golden"]["fail"].append((style, n, var))
            row["us"] = {
                "engine-generic": bench_bin(os.path.join(BUILD, style + ".engine-generic"), inp, n),
                "engine-stitch": bench_bin(os.path.join(BUILD, style + ".engine-stitch"), inp, n),
                "residual": bench_bin(os.path.join(BUILD, style + ".residual"), inp, n),
                "lxml": round(lxml_bench(style, inp, n), 1),
            }
            res[n] = row
            print(style, n, row["checks"], {k: v for k, v in row["us"].items()})
        results["styles"][style] = res
    with open(os.path.join(BUILD, "case1_results.json"), "w") as f:
        json.dump(results, f, indent=1)
    print("\nGOLDEN:", results["golden"]["pass"], "/", results["golden"]["total"] * 3,
          "сбои:", results["golden"]["fail"] or "нет")


if __name__ == "__main__":
    main()
