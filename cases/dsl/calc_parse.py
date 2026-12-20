#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
calc_parse.py — фронт-енд Arithmetics (Langium examples/arithmetics, MIT).
Зеркало грамматики, интерпретатора и валидатора проекта eclipse-langium/langium
на субстрате стенда karliukou_double (Кейс B «DSL-фреймворки»).

Пины семантики (эмпирические, по их CLI, Node 22):
  - приоритет операторов: % > ^ > * | / > + | - , все ЛЕВО-ассоциативны;
  - ключевые слова и имена символов регистронезависимы (ссылки);
  - контекст заполняется ПОСЛЕДОВАТЕЛЬНО: forward-ссылка = undefined;
  - undefined справа в бинарной операции → вернуть левый операнд (их guard);
  - undefined слева → NaN (JS-коэрция); вывод чисел = JS Number::toString;
  - валидатор (exit 1, stderr): «There are validation errors:» + строки
    «line N: MSG [text]», где N — 0-БАЗОВАЯ строка (в eval-выводе — 1-базовая!).

Режимы:
  python3 calc_parse.py prog.calc           → строки CLI (stdout, exit 0/1)
  python3 calc_parse.py --check prog.calc   → только диагностика валидатора
  python3 calc_parse.py --term prog.calc    → AST термами (вход refal2c --input term)
  python3 calc_parse.py --json prog.calc    → JSON {lines, values} (для sew_calc)

© Корлюков Павел Николаевич (Pavel Karliukou), 2026.
"""
import sys

RESERVED = {"module", "def"}          # ключевые слова (регистронезависимы)


class Undef:
    """Сентинел JS-undefined (их evalExpression возвращает undefined)."""
    __slots__ = ()

    def __repr__(self):
        return "UNDEF"


UNDEF = Undef()


class Def:
    """Определение функции (их Definition в контексте)."""
    __slots__ = ("name", "params", "expr")

    def __init__(self, name, params, expr):
        self.name, self.params, self.expr = name, params, expr


# ---------------------------------------------------------------- токенизатор
class Tok:
    __slots__ = ("kind", "text", "line", "start", "end")

    def __init__(self, kind, text, line, start, end):
        self.kind, self.text = kind, text
        self.line, self.start, self.end = line, start, end


def tokenize(src):
    toks, i, line, n = [], 0, 0, len(src)
    while i < n:
        c = src[i]
        if c == "\n":
            line += 1
            i += 1
            continue
        if c in " \t\r":
            i += 1
            continue
        if src.startswith("//", i):
            j = src.find("\n", i)
            i = n if j < 0 else j
            continue
        if src.startswith("/*", i):
            j = src.find("*/", i + 2)
            if j < 0:
                i = n
            else:
                line += src.count("\n", i, j)
                i = j + 2
            continue
        st = i
        if c.isalpha() or c == "_":
            i += 1
            while i < n and (src[i].isalnum() or src[i] == "_"):
                i += 1
            toks.append(Tok("id", src[st:i], line, st, i))
            continue
        if c.isdigit():
            i += 1
            while i < n and src[i].isdigit():
                i += 1
            if i < n and src[i] == "." and i + 1 < n and src[i + 1].isdigit():
                i += 1
                while i < n and src[i].isdigit():
                    i += 1
            toks.append(Tok("num", src[st:i], line, st, i))
            continue
        if c in "()+-*/^%;:,":
            toks.append(Tok(c, c, line, st, st + 1))
            i += 1
            continue
        toks.append(Tok("?", c, line, st, st + 1))
        i += 1
    toks.append(Tok("eof", "", line, n, n))
    return toks


# ---------------------------------------------------------------- парсер
class Parser:
    def __init__(self, src):
        self.src = src
        self.t = tokenize(src)
        self.i = 0

    def peek(self):
        return self.t[self.i]

    def next(self):
        tok = self.t[self.i]
        self.i += 1
        return tok

    def at_kw(self, word):
        tok = self.peek()
        return tok.kind == "id" and tok.text.lower() == word

    def eat_kw(self, word):
        if not self.at_kw(word):
            raise SyntaxError("ожидалось %r, найдено %r (строка %d)"
                              % (word, self.peek().text, self.peek().line + 1))
        return self.next()

    def eat(self, kind):
        tok = self.peek()
        if tok.kind != kind:
            raise SyntaxError("ожидалось %r, найдено %r (строка %d)"
                              % (kind, tok.text, tok.line + 1))
        return self.next()

    def name(self):
        tok = self.peek()
        if tok.kind != "id" or tok.text.lower() in RESERVED:
            raise SyntaxError("ожидалось имя, найдено %r (строка %d)"
                              % (tok.text, tok.line + 1))
        return self.next()

    def parse_module(self):
        self.eat_kw("module")
        nm = self.name()
        stmts = []
        while self.peek().kind != "eof":
            stmts.append(self.stmt())
        return {"name": nm.text, "stmts": stmts}

    def stmt(self):
        if self.at_kw("def"):
            self.next()
            nm = self.name()
            params, has_par = [], False
            if self.peek().kind == "(":
                has_par = True
                self.next()
                params.append(self.name())
                while self.peek().kind == ",":
                    self.next()
                    params.append(self.name())
                self.eat(")")
            self.eat(":")
            expr = self.expr()
            self.eat(";")
            return {"k": "def", "lc": nm.text.lower(), "src": nm.text,
                    "name_tok": nm,
                    "params": [{"lc": t.text.lower(), "src": t.text, "tok": t}
                               for t in params],
                    "expr": expr, "has_par": has_par}
        expr = self.expr()
        self.eat(";")
        return {"k": "ev", "expr": expr}

    # приоритет: % > ^ > * | / > + | - , всё лево-ассоциативно
    def expr(self):
        return self.bin_loop(self.mul, ("+", "-"))

    def bin_loop(self, sub, ops):
        left = sub()
        while self.peek().kind in ops:
            op = self.next().kind
            right = sub()
            left = {"k": "bin", "op": op, "l": left, "r": right,
                    "line": left["line"], "start": left["start"],
                    "end": right["end"]}
        return left

    def mul(self):
        return self.bin_loop(self.pow_, ("*", "/"))

    def pow_(self):
        return self.bin_loop(self.mod, ("^",))

    def mod(self):
        return self.bin_loop(self.prim, ("%",))

    def prim(self):
        tok = self.peek()
        if tok.kind == "(":
            self.next()
            e = self.expr()
            par = self.eat(")")
            # их CST: текст выражения включает внешние скобки
            e = dict(e)
            e["start"], e["end"], e["line"] = tok.start, par.end, tok.line
            return e
        if tok.kind == "num":
            self.next()
            return {"k": "num", "v": float(tok.text),
                    "line": tok.line, "start": tok.start, "end": tok.end}
        if tok.kind == "id" and tok.text.lower() not in RESERVED:
            self.next()
            args = []
            end = tok.end
            if self.peek().kind == "(":
                self.next()
                if self.peek().kind != ")":
                    args.append(self.expr())
                    while self.peek().kind == ",":
                        self.next()
                        args.append(self.expr())
                par = self.eat(")")
                end = par.end
            return {"k": "call", "lc": tok.text.lower(), "src": tok.text,
                    "tok": tok, "args": args,
                    "line": tok.line, "start": tok.start, "end": end}
        raise SyntaxError("неожиданный токен %r (строка %d)"
                          % (tok.text, tok.line + 1))


def parse_module(src):
    mod = Parser(src).parse_module()
    mod["src"] = src
    return mod


# ------------------------------------------------- форматирование чисел (JS)
def js_num(v):
    """JS Number::toString (как console.log в их CLI). Зеркало C js_num."""
    import math
    if isinstance(v, Undef):
        return "undefined"
    if v != v:
        return "NaN"
    if v == float("inf"):
        return "Infinity"
    if v == float("-inf"):
        return "-Infinity"
    if v == 0.0:
        return "0"
    neg = v < 0
    av = -v if neg else v
    if av == math.floor(av) and av < 1e21:
        return ("-" if neg else "") + "%.0f" % av
    for prec in range(1, 18):
        sci = "%.*e" % (prec - 1, v)
        if float(sci) == v:
            break
    mant, exp = sci.split("e")
    if mant[0] == "-":
        mant = mant[1:]
    digs = mant.replace(".", "")
    X = int(exp)
    digs = digs.rstrip("0") or "0"
    out = "-" if neg else ""
    if -6 <= X < 21:
        if X >= len(digs) - 1:
            out += digs + "0" * (X - (len(digs) - 1))
        elif X >= 0:
            out += digs[:X + 1] + "." + digs[X + 1:]
        else:
            out += "0." + "0" * (-X - 1) + digs
    else:
        out += digs[0]
        if len(digs) > 1:
            out += "." + digs[1:]
        out += "e%s%d" % ("-" if X < 0 else "+", abs(X))
    return out


# ------------------------------------------------- интерпретатор (их evaluator)
import math


def apply_op(op, x, y):
    if op == "+":
        r = x + y
    elif op == "-":
        r = x - y
    elif op == "*":
        r = x * y
    elif op == "/":
        if y == 0:
            raise RuntimeError("Division by zero")   # их uncaught Error
        r = x / y
    elif op == "^":
        r = math.pow(x, y)
    else:  # '%'
        r = math.fmod(x, y)                          # JS % = fmod (не Python %)
    return r + 0.0 if r == r else float("nan")


def eval_expr(e, ctx):
    if e["k"] == "num":
        return e["v"]
    if e["k"] == "bin":
        left = eval_expr(e["l"], ctx)
        right = eval_expr(e["r"], ctx)
        if isinstance(right, Undef):
            return left                              # их guard: right===undefined
        if isinstance(left, Undef):
            return float("nan")                      # JS: undefined <op> x = NaN
        return apply_op(e["op"], left, right)
    # call
    val = ctx.get(e["lc"], UNDEF)
    if not isinstance(val, Def):
        return val                                   # число/undefined → как есть
    if len(val.params) != len(e["args"]):
        raise RuntimeError(
            "Function definition and its call have different number of arguments: "
            + val.name)                              # их uncaught Error
    local = dict(ctx)
    for p, a in zip(val.params, e["args"]):
        local[p["lc"]] = eval_expr(a, ctx)           # арги — в контексте вызывающего
    return eval_expr(val.expr, local)


def run_module(mod):
    """→ список (line1, text, value) для каждого Evaluation; их interpretEvaluations."""
    ctx, out = {}, []
    for st in mod["stmts"]:
        if st["k"] == "def":
            if st["has_par"]:
                ctx[st["lc"]] = Def(st["lc"], st["params"], st["expr"])
            else:
                ctx[st["lc"]] = eval_expr(st["expr"], ctx)
        else:
            e = st["expr"]
            out.append((e["line"] + 1,
                        mod_src_text(mod, e),
                        eval_expr(e, ctx)))
    return out


def mod_src_text(mod, e):
    return mod["src"][e["start"]:e["end"]]


# ------------------------------------------------- валидатор (их ArithmeticsValidator)
def check_module(mod, src):
    """Список диагностик: (line0, message, bracket_text) — их document.diagnostics."""
    diags = []
    defs = [st for st in mod["stmts"] if st["k"] == "def"]

    # checkUniqueDefinitions / checkUniqueParameters: «Duplicate definition name: X»
    def dup_check(items, key):
        seen, order = {}, []
        for it in items:
            nm = it["src"]
            seen.setdefault(nm.lower(), []).append(it)
            order.append(nm.lower())
        for k in dict.fromkeys(order):
            group = seen[k]
            if len(group) > 1:
                for it in group:
                    t = it["name_tok"] if key == "def" else it["tok"]
                    diags.append((t.line, "Duplicate definition name: " + t.text,
                                  t.text))

    dup_check(defs, "def")
    for st in defs:
        dup_check(st["params"], "param")

    # checkDivByZero: правый операнд == 0 при ПУСТОМ контексте
    def div0(e):
        if e["k"] == "bin":
            if e["op"] in ("/", "%"):
                v = eval_expr(e["r"], {})
                if not isinstance(v, Undef) and v == 0:
                    diags.append((e["line"], "Division by zero is detected.",
                                  src[e["start"]:e["end"]]))
            div0(e["l"])
            div0(e["r"])
        elif e["k"] == "call":
            for a in e["args"]:
                div0(a)

    for st in mod["stmts"]:
        div0(st["expr"])

    # checkMatchingParameters: разрешённый вызов с несовпадающим числом аргументов
    scope = {}
    for st in defs:
        scope.setdefault(st["lc"], st)
    for st in defs:
        for p in st["params"]:
            scope.setdefault("p:" + st["lc"] + ":" + p["lc"], p)

    def resolve(call, host):
        if host is not None and call["lc"] in {p["lc"] for p in host["params"]}:
            return "param"
        return scope.get(call["lc"])

    def arity(e, host):
        if e["k"] == "bin":
            arity(e["l"], host)
            arity(e["r"], host)
        elif e["k"] == "call":
            tgt = resolve(e, host)
            if isinstance(tgt, dict) and tgt.get("k") == "def" and e["args"]:
                if len(tgt["params"]) != len(e["args"]):
                    a0 = e["args"][0]
                    diags.append((a0["line"],
                                  "Function %s expects %d parameters, but %d were given."
                                  % (tgt["src"], len(tgt["params"]), len(e["args"])),
                                  src[a0["start"]:a0["end"]]))
            for a in e["args"]:
                arity(a, host)

    for st in mod["stmts"]:
        arity(st["expr"], st if st["k"] == "def" else None)

    # неразрешённые ссылки (их linking diagnostic)
    def unresolved(e, host):
        if e["k"] == "bin":
            unresolved(e["l"], host)
            unresolved(e["r"], host)
        elif e["k"] == "call":
            if resolve(e, host) is None:
                diags.append((e["tok"].line,
                              "Could not resolve reference to AbstractDefinition named '%s'."
                              % e["src"], e["src"]))
            for a in e["args"]:
                unresolved(a, host)

    for st in mod["stmts"]:
        unresolved(st["expr"], st if st["k"] == "def" else None)

    # checkFunctionRecursion — точный порт их алгоритма (BFS + callsTree)
    diags.extend(recursion_diags(defs))
    return diags


class NFC:
    __slots__ = ("call", "host")

    def __init__(self, call, host):
        self.call, self.host = call, host


def _select_calls(host, e):
    """Их NestedFunctionCall.selectCalls: обходит бинарные узлы, аргументы
    вызовов НЕ заходит; yield только разрешённых вызовов-определений."""
    if e["k"] == "call":
        if isinstance(resolve_call(e, host), dict):
            yield NFC(e, host)
    elif e["k"] == "bin":
        for sub in (e["l"], e["r"]):
            if sub:
                yield from _select_calls(host, sub)


def resolve_call(call, host):
    if host is not None and call["lc"] in {p["lc"] for p in host["params"]}:
        return "param"
    return _DEFS_BY_LC.get(call["lc"])


_DEFS_BY_LC = {}


def recursion_diags(defs):
    global _DEFS_BY_LC
    _DEFS_BY_LC = {}
    for st in defs:
        _DEFS_BY_LC.setdefault(st["lc"], st)

    traversed = set()

    def not_traversed(defn):
        if id(defn) not in traversed:
            traversed.add(id(defn))
            yield from _select_calls(defn, defn["expr"])

    calls_tree = {}       # call-id -> NFC (родитель)
    call_cycles = []

    def bfs_step(parent):
        ref = resolve_call(parent.call, parent.host)
        uncycled = []
        if parent.host is ref:
            call_cycles.append([parent])
        for child in not_traversed(ref):
            calls_tree[id(child.call)] = parent
            cyc = cycle_select(child, calls_tree)
            if cyc:
                call_cycles.append(cyc)
            else:
                uncycled.append(child)
        return uncycled

    def cycle_select(to, tree):
        # их FunctionCallCycle.select: ref — ССЫЛКА РЕБЁНКА (to.call.func.ref)
        ref = resolve_call(to.call, to.host)
        parent = tree.get(id(to.call))
        while parent:
            if parent.host is ref:
                return [parent, to]
            parent = tree.get(id(parent.call))
        return None

    def root_stream():
        for st in defs:
            yield from not_traversed(st)

    for call in root_stream():
        remaining = [call]
        while remaining:
            nxt = []
            for c in remaining:
                nxt.extend(bfs_step(c))
            remaining = nxt

    diags = []
    for cyc in call_cycles:
        seq = list(iterate_back(cyc, calls_tree))

        def to_str(nfc):
            tgt = resolve_call(nfc.call, nfc.host)
            return "%s()" % tgt["src"]

        msg = "->".join(to_str(nfc) for nfc in reversed(seq))
        for nfc in seq:
            t = nfc.call["tok"]
            diags.append((t.line, "Recursion is not allowed [%s]" % msg, t.text))
    return diags


def iterate_back(cycle, tree):
    start, end = cycle[0], cycle[-1]
    yield end
    if start is end:
        return
    parent = tree.get(id(end.call))
    while parent:
        yield parent
        if parent.call is start.call:
            break
        parent = tree.get(id(parent.call))


# ------------------------------------------------- эмиттер AST-термов
def emit_term(mod):
    def q(s):
        return "'" + s.replace("'", "") + "'"

    def ex(e):
        if e["k"] == "num":
            v = e["v"]
            return "(num #%s)" % ("%.17g" % v)
        if e["k"] == "bin":
            return "(bin %s %s %s)" % (q(e["op"]), ex(e["l"]), ex(e["r"]))
        return "(call %s %s (%s))" % (e["lc"], e["src"],
                                      " ".join(ex(a) for a in e["args"]))

    out = ["(mod %s (" % mod["name"]]
    for st in mod["stmts"]:
        if st["k"] == "def":
            if st["has_par"]:
                out.append("(def %s (%s) %s)"
                           % (st["lc"], " ".join(p["lc"] for p in st["params"]),
                              ex(st["expr"])))
            else:
                out.append("(defc %s %s)" % (st["lc"], ex(st["expr"])))
        else:
            e = st["expr"]
            out.append("(ev #%d %s %s)"
                       % (e["line"] + 1, q(mod_src_text(mod, e)), ex(e)))
    out.append("))")
    return " ".join(out)


# ------------------------------------------------- CLI
def main():
    mode = "eval"
    rest = []
    for a in sys.argv[1:]:
        if a in ("--check", "--term", "--json"):
            mode = a[2:]
        else:
            rest.append(a)
    args = rest
    if not args:
        print(__doc__, file=sys.stderr)
        sys.exit(1)
    src = open(args[0]).read()
    try:
        mod = parse_module(src)
    except SyntaxError as e:
        if mode in ("term", "json"):
            raise
        # синтаксические ошибки вне golden-контура (как и у них — иной формат)
        print("syntax: %s" % e, file=sys.stderr)
        sys.exit(1)

    if mode == "term":
        print(emit_term(mod))
        return

    diags = check_module(mod, src)
    if diags:
        if mode != "json":
            print("There are validation errors:", file=sys.stderr)
            for line0, msg, text in diags:
                print("line %d: %s [%s]" % (line0, msg, text), file=sys.stderr)
        sys.exit(1)

    lines = run_module(mod)
    if mode == "json":
        import json
        print(json.dumps({"lines": [[ln, tx, js_num(v)] for ln, tx, v in lines]}))
        return
    for ln, tx, v in lines:
        print("line %d: %s ===> %s" % (ln, tx, js_num(v)))


if __name__ == "__main__":
    main()
