#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gen_inputs.py — входы Кейса 1 (однострочные XML, детерминированно).
© Корлюков Павел Николаевич (Pavel Karliukou), 2026."""
import os
import sys

SIZES = [8, 16, 32, 64, 128, 256]
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "inputs")


def rows_copy(n):
    return "<doc>" + "".join(
        "<row><a>A%d</a><b>B%d</b><c>C%d</c></row>" % (i, i, i) for i in range(1, n + 1)) + "</doc>"


def rows_select(n):
    out = []
    for i in range(1, n + 1):
        if i == 2:  # целевая строка — фиксированная позиция
            out.append("<row><id>0432</id><firstname>John</firstname>"
                       "<lastname>Smith</lastname><city>Riga</city></row>")
        else:
            out.append("<row><id>I%04d</id><firstname>F%d</firstname>"
                       "<lastname>L%d</lastname><city>C%d</city></row>" % (i, i, i, i))
    return "<doc>" + "".join(out) + "</doc>"


def rows_wrap(n):
    return "<doc>" + "".join(
        "<row><id>A%d</id><dept>D%d</dept><code>C%d</code><name>N%d</name></row>" % (i, i, i, i)
        for i in range(1, n + 1)) + "</doc>"


def rows_columns(n):
    return "<table>" + "".join(
        "<row><a>A%d</a><b>B%d</b><c>C%d</c></row>" % (i, i, i) for i in range(1, n + 1)) + "</table>"


GEN = {"copy": rows_copy, "reverse": rows_copy, "select": rows_select,
       "wrap": rows_wrap, "columns": rows_columns}


def main():
    os.makedirs(OUT, exist_ok=True)
    for style, fn in GEN.items():
        for n in SIZES:
            path = os.path.join(OUT, "%s_%d.xml" % (style, n))
            open(path, "w").write(fn(n) + "\n")
    print("inputs:", len(GEN) * len(SIZES), "файлов в", OUT)


if __name__ == "__main__":
    main()
