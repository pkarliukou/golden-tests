#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
sew_calc.py — специализатор Arithmetics (Кейс B): программа -> остаток.
Шитьё Футамуры-1 на субстрате стенда: интерпретатор + программа -> остаток.

Режимы:
  python3 sew_calc.py prog.calc           -> остаток .ref (структура сохранена:
                                             разбор/перебор/контекст свёрнуты,
                                             арифметика ВЫПОЛНЯЕТСЯ в рантайме)
  python3 sew_calc.py --fold prog.calc    -> полная свёртка: значения
                                             вычисляются при шитье (потолок)

Семантика шитья (точно их evaluator.ts): контекст ПОСЛЕДОВАТЕЛЬНЫЙ; свободные
имена тела функции разрешаются в контексте ВЫЗЫВАЮЩЕГО (localContext = копия
ctx вызывающего + параметры); undefined СПРАВА -> вернуть левый; undefined
СЛЕВА -> NaN. Рекурсия запрещена их валидатором — инлайнинг гарантированно
завершается.
© Корлюков Павел Николаевич (Pavel Karliukou), 2026.
"""
import sys

from calc_parse import (parse_module, check_module, js_num, eval_expr,
                        UNDEF, Undef, Def, run_module)


class SewError(Exception):
    pass


def q(s):
    """Атом в апострофах (безопасно: апострофов в исходниках .calc нет)."""
    if "'" in s:
        raise SewError("апостроф в тексте: %r" % s)
    return "'" + s + "'"


def numlit(v):
    return "#%.17g" % v


class Sewer:
    def __init__(self, mod, fold=False):
        self.mod = mod
        self.fold = fold
        self.nodes = 0

    def bump(self):
        self.nodes += 1
        if self.nodes > 200000:
            raise SewError("раздувание остатка (>200000 узлов)")

    # остаточное выражение -> (класс, код): класс 'num' | 'undef'
    def rexpr(self, e, env):
        self.bump()
        if e["k"] == "num":
            return ("num", numlit(e["v"]))
        if e["k"] == "bin":
            lk, lc = self.rexpr(e["l"], env)
            rk, rc = self.rexpr(e["r"], env)
            if rk == "undef":
                return (lk, lc)                  # их guard: правый undefined -> левый
            if lk == "undef":
                return ("num", "<Fnan>")         # JS: undefined <op> x = NaN
            opmap = {"+": "Fadd", "-": "Fsub", "*": "Fmul",
                     "/": "Fdiv", "^": "Fpow", "%": "Fmod"}
            return ("num", "<%s %s %s>" % (opmap[e["op"]], lc, rc))
        # call
        tgt = env.get(e["lc"])
        if tgt is None or tgt[0] == "undef":
            return ("undef", "(undef)")
        if tgt[0] == "num":
            return tgt                           # число: арги игнорируются (их код)
        # ('def', params, body)
        _, params, body = tgt
        if len(params) != len(e["args"]):
            raise SewError("arity: %s" % e["src"])   # их валидатор ловит раньше
        local = dict(env)
        for p, a in zip(params, e["args"]):
            local[p["lc"]] = self.rexpr(a, env)  # арги — в контексте вызывающего
        return self.rexpr(body, local)

    def line_code(self, line, text, klass, code):
        if klass == "undef":
            val = "'undefined'"
        else:
            val = "<Fn2s %s>" % code
        return ("<Fcat 'line ' <Fn2s %s> ': ' %s ' ===> ' %s <Fnl>>"
                % (numlit(float(line)), q(text), val))

    def sew(self):
        if self.fold:
            lines = []
            for ln, tx, v in run_module(self.mod):
                val = "undefined" if isinstance(v, Undef) else js_num(v)
                lines.append("<Fcat %s <Fnl>>" % q("line %d: %s ===> %s" % (ln, tx, val)))
            return self.wrap(lines)
        # шитьё: значения defc — СТАТИЧЕСКИЕ константы (их evaluator вычисляет
        # их при загрузке модуля); арифметика вычислений остаётся живой.
        env = {}      # имя -> ('num', код) | ('undef',) | ('def', params, body)
        ctxv = {}     # их последовательный контекст (для свёртки defc)
        lines = []
        for st in self.mod["stmts"]:
            if st["k"] == "def":
                if st["has_par"]:
                    env[st["lc"]] = ("def", st["params"], st["expr"])
                    ctxv[st["lc"]] = Def(st["lc"], st["params"], st["expr"])
                else:
                    v = eval_expr(st["expr"], ctxv)
                    ctxv[st["lc"]] = v
                    env[st["lc"]] = ("undef",) if isinstance(v, Undef) \
                        else ("num", numlit(v))
            else:
                e = st["expr"]
                klass, code = self.rexpr(e, env)
                text = self.mod["src"][e["start"]:e["end"]]
                lines.append(self.line_code(e["line"] + 1, text, klass, code))
        return self.wrap(lines)

    def wrap(self, lines):
        head = ("* остаток — сгенерирован sew_calc.py%s из %s\n"
                "* шитьё: интерпретация свёрнута (разбор/контекст/перебор); "
                "значения defc — константы шитья; "
                "%s\n"
                "$ENTRY Go {\n"
                % (" (--fold)" if self.fold else "",
                   self.mod.get("src_name", "prog.calc"),
                   "значения посчитаны при шитье" if self.fold
                   else "арифметика выполняется в рантайме"))
        if not lines:
            return head + "  = ;\n}\n"
        body = "\n".join("    " + ln for ln in lines)
        return head + "  = <Fcat\n%s  >;\n}\n" % body


def main():
    args = sys.argv[1:]
    fold = False
    if args and args[0] == "--fold":
        fold = True
        args = args[1:]
    if not args:
        print(__doc__, file=sys.stderr)
        sys.exit(1)
    src = open(args[0]).read()
    mod = parse_module(src)
    mod["src_name"] = args[0]
    diags = check_module(mod, src)
    if diags:
        # валидаторный контур: как CLI Langium (exit 1)
        print("There are validation errors:", file=sys.stderr)
        for line0, msg, text in diags:
            print("line %d: %s [%s]" % (line0, msg, text), file=sys.stderr)
        sys.exit(1)
    print(Sewer(mod, fold).sew())


if __name__ == "__main__":
    main()
