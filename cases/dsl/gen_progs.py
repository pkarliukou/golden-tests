#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gen_progs.py — бенчмарк-корпус Arithmetics (Кейс B).

Семейства (N = число вычислений): seq (цепочки def), deep (вложенные
выражения), calls (функции с параметрами), mix (смешанное), fmt (форматирование
дробных значений). Размеры 8..256. Все программы ВАЛИДНЫ (рекурсия и прочие
диагностики — отдельный error-tier).
© Корлюков Павел Николаевич (Pavel Karliukou), 2026.
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
PROGS = os.path.join(HERE, "progs")


def gen_seq(n):
    L = ["// семейство seq: последовательные def + вычисления",
         "module seq", ""]
    L.append("def d1: 1.5;")
    for i in range(2, n + 1):
        L.append("def d%d: d%d + 0.25;" % (i, i - 1))
    for i in range(1, n + 1):
        L.append("d%d * 2 + 1;" % i)
    return "\n".join(L) + "\n"


def gen_deep(n):
    L = ["// семейство deep: вложенные выражения (глубина 8)",
         "module deep", ""]
    for i in range(1, n + 1):
        e = "%d.25" % i
        for d in range(8):
            e = "(%s + %d.5) * 1.0625" % (e, d + 1)
        L.append(e + ";")
    return "\n".join(L) + "\n"


def gen_calls(n):
    L = ["// семейство calls: функции с параметрами, транзитивные вызовы",
         "module calls", ""]
    L.append("def add(x, y): x + y;")
    L.append("def scale(v): v * 1.125;")
    for i in range(1, n + 1):
        L.append("def f%d(x): add(x, %d.5);" % (i, i))
    for i in range(1, n + 1):
        if i == 1:
            L.append("scale(f%d(%d.25));" % (i, i))
        else:
            L.append("scale(f%d(f%d(%d.25)));" % (i, i - 1, i))
    return "\n".join(L) + "\n"


def gen_mix(n):
    L = ["// семейство mix: чередование def/вычислений",
         "module mix", ""]
    L.append("def c1: 2.5;")
    for i in range(2, n + 1):
        L.append("c%d * 1.5;" % (i - 1))
        L.append("def c%d: c%d + 0.125;" % (i, i - 1))
    L.append("c%d;" % n)
    return "\n".join(L) + "\n"


def gen_fmt(n):
    L = ["// семейство fmt: дробные значения (форматирование JS-строк)",
         "module fmt", ""]
    for i in range(1, n + 1):
        L.append("%d.333333 / %d.7 + 0.1;" % (i + 3, i + 1))
    return "\n".join(L) + "\n"


FAMILIES = [("seq", gen_seq), ("deep", gen_deep), ("calls", gen_calls),
            ("mix", gen_mix), ("fmt", gen_fmt)]
SIZES = [8, 16, 32, 64, 128, 256]


def main():
    os.makedirs(PROGS, exist_ok=True)
    made = 0
    for name, fn in FAMILIES:
        for n in SIZES:
            p = os.path.join(PROGS, "%s_%03d.calc" % (name, n))
            open(p, "w").write(fn(n))
            made += 1
    print("programs:", made, "->", PROGS)


if __name__ == "__main__":
    main()
