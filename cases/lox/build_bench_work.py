#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_bench_work.py — масштабированные копии их test/benchmark (чтобы
интерпретируемые версии завершались). Константы правятся точечно, каждая
изменённая строка печатается. Оригиналы не трогаются."""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
CI_ROOT = os.environ.get("CRAFTINGINTERPRETERS", "/home/user/craftinginterpreters")
SRC = os.path.join(CI_ROOT, "test/benchmark")
DST = os.path.join(HERE, "bench_work")
os.makedirs(DST, exist_ok=True)

PATCH = {
    "fib.lox":            [("fib(35)", "fib(27)")],
    "binary_trees.lox":   [("var maxDepth = 14;", "var maxDepth = 11;")],
    "trees.lox":          [("Tree(8)", "Tree(7)"),
                           ("i < 100; i = i + 1", "i < 10; i = i + 1")],
    "method_call.lox":    [("var n = 100000;", "var n = 1000;")],
    "properties.lox":     [("i < 500000", "i < 5000")],
    "instantiation.lox":  [("i < 500000", "i < 5000")],
    "invocation.lox":     [("i < 500000", "i < 5000")],
    "zoo.lox":            [("sum < 10000000", "sum < 50000")],
    "equality.lox":       [("i < 10000000", "i < 100000")],
    "string_equality.lox": [("i < 100000", "i < 5000")],
    # zoo_batch.lox — time-driven (while clock()-start < 10), в таблицу не идёт
}

for name, subs in PATCH.items():
    src = open(os.path.join(SRC, name)).read()
    for a, b in subs:
        if a not in src:
            raise SystemExit("не найдено %r в %s" % (a, name))
        n = src.count(a)
        src = src.replace(a, b)
        print("%-22s %r -> %r  x%d" % (name, a, b, n))
    open(os.path.join(DST, name), "w").write(src)
print("OK ->", DST)
