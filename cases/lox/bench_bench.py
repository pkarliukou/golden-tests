#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bench_bench.py — замеры их test/benchmark на 4 исполнителях:
jlox (Java) / lox_py (зеркало) / loxeval (субстратная модель) / шитый остаток.
Стена: время стены (сек), min по репам; вывод программ сверяется между собой."""
import json
import os
import subprocess
import time

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, "bench_work")
PROGS = ["fib.lox", "binary_trees.lox", "trees.lox", "method_call.lox",
         "properties.lox", "instantiation.lox", "invocation.lox", "zoo.lox",
         "equality.lox", "string_equality.lox"]
CI_ROOT = os.environ.get("CRAFTINGINTERPRETERS", "/home/user/craftinginterpreters")
JLOX = ["java", "-cp", os.path.join(CI_ROOT, "build/java"),
        "com.craftinginterpreters.lox.Lox"]

RUNNERS = {
    "jlox":    lambda p: JLOX + [p],
    "lox_py":  lambda p: ["python3", os.path.join(HERE, "lox_py.py"), p],
    "loxeval": lambda p: ["bash", os.path.join(HERE, "lox_run.sh"), p],
    "sewn":    lambda p: ["bash", os.path.join(HERE, "sew_run.sh"), p],
}

def run_one(cmd, timeout):
    t0 = time.perf_counter()
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    dt = time.perf_counter() - t0
    return dt, r.returncode, r.stdout, r.stderr

def _isfloat(s):
    try:
        float(s)
        return True
    except ValueError:
        return False


def main():
    os.makedirs(os.path.join(HERE, "build"), exist_ok=True)
    reps = {"jlox": 3, "lox_py": 1, "loxeval": 1, "sewn": 3}
    out = {}
    for prog in PROGS:
        path = os.path.join(WORK, prog)
        out[prog] = {}
        # прогрев шитого: сборка остатка вне замера
        subprocess.run(RUNNERS["sewn"](path), capture_output=True, timeout=1200)
        for name, mk in RUNNERS.items():
            best, rc, so, se = None, None, None, None
            try:
                for _ in range(reps[name]):
                    dt, rc, so, se = run_one(mk(path), 1200)
                    best = dt if best is None else min(best, dt)
            except subprocess.TimeoutExpired:
                best, rc, so, se = -1.0, "timeout", "", ""
            out[prog][name] = {"wall_s": round(best, 3), "rc": rc,
                               "out_head": "\n".join(so.splitlines()[:3])}
            print("%-20s %-8s %8.3fs rc=%s" % (prog, name, best, rc), flush=True)
            with open(os.path.join(HERE, "build", "bench_results.json"), "w") as f:
                json.dump(out, f, indent=1)
        # сверка вывода (без строк-времён)
        def strip(s):
            return [x for x in s.splitlines() if not _isfloat(x)]
        so_j = subprocess.run(RUNNERS["jlox"](path), capture_output=True,
                              text=True, timeout=1200).stdout
        so_s = subprocess.run(RUNNERS["sewn"](path), capture_output=True,
                              text=True, timeout=1200).stdout
        ok = strip(so_j) == strip(so_s)
        out[prog]["sewn_matches_jlox"] = ok
        out[prog]["out_lines"] = len(strip(so_j))
        print("%-20s вывод sewn==jlox (без таймингов): %s (%d строк)"
              % (prog, ok, len(strip(so_j))), flush=True)
    json.dump(out, open(os.path.join(HERE, "build", "bench_results.json"), "w"),
              indent=1)
    print("saved build/bench_results.json")

if __name__ == "__main__":
    main()
