#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
run.py — матрица замеров Кейса B (Arithmetics):
 engine-generic / engine-stitch (модельный интерпретатор на субстрате),
 residual / residual-fold (остаток после шитья) + error-tier (диагностика)
 + отсчёт golden CLI (Node, полный конвейер их CLI).
Итоги: build/caseB_results.json, stdout — сводка.
© Корлюков Павел Николаевич (Pavel Karliukou), 2026.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, "build")
PROGS = os.path.join(HERE, "progs")
GOLDEN = os.path.join(HERE, "golden")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "refal2c"))
from refal2c import parse_file, emit_c

# Внешние оракулы Кейса B: Langium arithmetics (нужна сборка под Node >= 21)
# и сам Node. Переопределение: LANGIUM_ARITH (корень arithmetics), NODE.
A = os.environ.get("LANGIUM_ARITH", "/home/user/langium/examples/arithmetics")
CLI = os.path.join(A, "bin", "cli.js")
NODE = os.environ.get("NODE") or (
    "/home/user/tools/node22/bin/node"
    if os.path.exists("/home/user/tools/node22/bin/node")
    else shutil.which("node") or "node")
BENCH = 30
COMPILER = "gcc"


def sh(cmd, **kw):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True, **kw)


def compile_c(src, out):
    r = sh("gcc -O2 -o %s %s -lpthread -lm" % (out, src))
    return r.returncode == 0


def compile_ref(refpath, entry, inp, generic, outc):
    src = open(refpath).read()
    funcs, entry_decl = parse_file(src)
    entry = entry or entry_decl or funcs[0][0]
    c = emit_c(refpath, funcs, entry=entry, style="content",
               generic=generic, input_mode=inp)
    open(outc, "w").write(c)
    return outc

ENGINE_SRC = os.path.join(HERE, "calc_eval.ref")
GENERIC = os.path.join(BUILD, "eval.generic")
STITCH = os.path.join(BUILD, "eval.stitch")


def sh(cmd, **kw):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True, **kw)


def build_engines():
    os.makedirs(BUILD, exist_ok=True)
    for gen, out, tag in ((True, GENERIC, "gen"), (False, STITCH, "st")):
        cc = compile_ref(ENGINE_SRC, "Go", "term", gen,
                         os.path.join(BUILD, "eval_%s.c" % tag))
        if not compile_c(cc, out):
            raise SystemExit("сборка движка: " + out)


def node_eval(path):
    r = sh("%s %s eval %s" % (NODE, CLI, path))
    return r.stdout, r.stderr, r.returncode


def node_wall(path, reps=15):
    """Полный цикл их CLI (со стартом Node), мс; минус старт."""
    t = []
    for _ in range(reps):
        t0 = time.perf_counter()
        sh("%s %s eval %s" % (NODE, CLI, path))
        t.append((time.perf_counter() - t0) * 1e3)
    t0 = time.perf_counter()
    for _ in range(reps):
        sh("%s -e 0" % NODE)
    base = (time.perf_counter() - t0) * 1e3 / reps
    t.sort()
    return t[len(t) // 2] - base


def run_bin(binpath, args):
    return sh("%s %s" % (binpath, " ".join(args)))


def bench_bin(binpath, arg, bench=BENCH):
    r = run_bin(binpath, [arg, "--bench", str(bench)])
    if r.returncode != 0:
        raise SystemExit("run %s: %s" % (binpath, r.stderr[:200]))
    m = re.search(r"median~([0-9.]+) us", r.stderr)
    if not m:
        raise SystemExit("нет замера %s: %s" % (binpath, r.stderr[:200]))
    return float(m.group(1))


def main():
    build_engines()
    progs = sorted(f for f in os.listdir(PROGS) if f.endswith(".calc"))
    rows = []
    for fn in progs:
        path = os.path.join(PROGS, fn)
        g_out, g_err, g_rc = node_eval(path)
        if g_rc != 0:
            print("пропуск (их CLI отверг):", fn, file=sys.stderr)
            continue
        ast = os.path.join(BUILD, fn[:-5] + ".ast")
        open(ast, "w").write(sh("%s %s %s --term" % (sys.executable,
                               os.path.join(HERE, "calc_parse.py"), path)).stdout)
        row = {"prog": fn, "lines": open(path).read().count("\n"),
               "golden_lines": g_out.count("\n")}
        # движок (общие бинарники, вход .ast)
        row["engine_generic_us"] = bench_bin(GENERIC, ast)
        row["engine_stitch_us"] = bench_bin(STITCH, ast)
        # остаток (per-program бинарник)
        for tag, fold in (("residual", ""), ("residual_fold", "--fold")):
            ref = os.path.join(BUILD, fn[:-5] + "_" + tag + ".ref")
            c = os.path.join(BUILD, fn[:-5] + "_" + tag + ".c")
            b = os.path.join(BUILD, fn[:-5] + "_" + tag)
            open(ref, "w").write(sh("%s %s %s %s" % (sys.executable,
                                   os.path.join(HERE, "sew_calc.py"), fold, path)).stdout)
            cc = compile_ref(ref, "Go", "none", False, c)
            if not compile_c(cc, b):
                raise SystemExit("сборка остатка: " + fn)
            row[tag + "_us"] = bench_bin(b, path)
            # контроль: остаток == golden байт-в-байт
            r = run_bin(b, [path])
            if r.stdout != g_out:
                print("ОСТАТОК != golden:", fn, tag, file=sys.stderr)
        row["node_ms"] = node_wall(path)
        row["sew_speedup"] = row["engine_stitch_us"] / row["residual_us"]
        row["sew_fold_speedup"] = row["engine_stitch_us"] / row["residual_fold_us"]
        rows.append(row)
        print("%-16s eng %8.1f us | res %7.1f us | fold %6.1f us | node %7.1f ms | x%.1f"
              % (fn, row["engine_stitch_us"], row["residual_us"],
                 row["residual_fold_us"], row["node_ms"], row["sew_speedup"]))
    # error-tier: диагностика == golden CLI (корпус в golden/)
    err_cases = [
        ("recursions", os.path.join(GOLDEN, "recursions.calc")),
        ("t1_div0", os.path.join(GOLDEN, "t1_div0.calc")),
        ("t2_arity", os.path.join(GOLDEN, "t2_arity.calc")),
        ("t3_unknown", os.path.join(GOLDEN, "t3_unknown.calc")),
        ("dup", os.path.join(GOLDEN, "dup.calc")),
    ]
    err_rows = []
    for tag, path in err_cases:
        if not os.path.exists(path):
            continue
        g = sh("%s %s eval %s" % (NODE, CLI, path))
        r = sh("%s %s %s --check" % (sys.executable, os.path.join(HERE, "calc_parse.py"), path))
        ok = (r.stdout == g.stdout and r.stderr == g.stderr
              and r.returncode == g.returncode)
        err_rows.append({"case": tag, "ok": bool(ok)})
        print("error-tier %-11s %s" % (tag, "OK" if ok else "DIFF"))
    out = {"rows": rows, "error_tier": err_rows,
           "bench_reps": BENCH, "engine": COMPILER,           "note": "us = µs/итерация (warm --bench, in-process); "
                   "node_ms = полный цикл их CLI минус старт Node"}
    with open(os.path.join(BUILD, "caseB_results.json"), "w") as f:
        json.dump(out, f, indent=1)
    print("-> build/caseB_results.json")


if __name__ == "__main__":
    main()
