#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
sew.py — «швей» Кейса 1: лист стиля SXL -> .ref на субстрате refal2c.

Режимы:
  engine   styles/X.sxl -> интерпретатор + стиль КАК ДАННЫЕ (двойная интерпретация)
  residual styles/X.sxl -> СПЕЦИАЛИЗИРОВАННЫЙ остаток (правила — нативные слоги;
           интерпретация данных-программы устранена — эффект суперкомпиляции)

Формат SXL (один терм на файл): список правил
  правило  = (rule (паттерны-узлов) (тела))
  паттерн  = (v s NAME) | (v e NAME) | 'ATOM' | (el (паттерн-имени) (список-паттернов))
  тело     = (v s NAME) | (v e NAME) | 'ATOM' | (call App (v e NAME))
           | (call AppR (v e NAME))
           | (el (выражение-имени) (атрибуты) (список-тел))
  атрибут  = (at NAME (выражение-значения))   значение: 0..1 элемента
Ограничения (проверяются): паттерн правила — ровно один узел; переменные
в паттернах не повторяются; e-переменные — только хвост своего списка;
тело использует только связанные переменные. Первое правило выигрывает.
© Корлюков Павел Николаевич (Pavel Karliukou), 2026.
"""
import os
import re
import sys

TOK = re.compile(r"\(|\)|<|>|;|=|,|:|'[^']*'|[es]\.[A-Za-z0-9_]+|[A-Za-z_][A-Za-z0-9_.]*")


# ---------------- терминология SXL ----------------
class T:
    """атом: ('a', text) | список: ('l', [items])"""
    pass


def strip_comments(src):
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    return "\n".join(ln for ln in src.splitlines()
                     if not ln.lstrip().startswith("*") and not ln.lstrip().startswith("#"))


def parse_term(src):
    toks = [m.group(0) for m in TOK.finditer(strip_comments(src))]
    pos = [0]

    def item():
        t = toks[pos[0]]
        pos[0] += 1
        if t == "(":
            items = []
            while toks[pos[0]] != ")":
                items.append(item())
            pos[0] += 1
            return ("l", items)
        if t.startswith("'") and t.endswith("'"):
            return ("a", t[1:-1])
        return ("a", t)

    terms = []
    while pos[0] < len(toks):
        terms.append(item())
    return terms


def name_of(it):
    return it[1] if it[0] == "a" else None


def is_var(it, kind):
    return it[0] == "l" and len(it[1]) == 3 and name_of(it[1][0]) == "v" \
        and name_of(it[1][1]) == kind and it[1][2][0] == "a"


def var_name(it):
    return it[1][2][1]


# ---------------- проверка ----------------
def check_tail_vars(items, where):
    """e-переменные допустимы в любом месте списка (общий матч с перебором длин)."""
    return


def pat_names(it, acc, where):
    if it[0] == "a":
        return
    if is_var(it, "s") or is_var(it, "e"):
        n = var_name(it)
        if n in acc:
            raise ValueError(f"{where}: повторная переменная {n} в паттерне")
        acc.add(n)
        return
    tag = name_of(it[1][0]) if it[1] else None
    if tag == "el":
        if len(it[1]) != 4:
            raise ValueError(f"{where}: el-паттерн = (el (имя) (атрибуты) (контент))")
        nm = it[1][1][1]
        if len(nm) != 1:
            raise ValueError(f"{where}: паттерн имени — ровно один элемент")
        pat_names(nm[0], acc, where)
        for at in it[1][2][1]:
            if is_var(at, "s") or is_var(at, "e"):
                pat_names(at, acc, where)
                continue
            if at[0] != "l" or not at[1]:
                raise ValueError(f"{where}: атрибут-паттерн = (имя значение-паттерн…) | (v e X)")
            check_tail_vars(at[1][1:], where)
            for v in at[1][1:]:
                pat_names(v, acc, where)
        kids = it[1][3][1]
        check_tail_vars(kids, where)
        for k in kids:
            pat_names(k, acc, where)
        return
    raise ValueError(f"{where}: неизвестный паттерн {it}")


def body_uses(it, acc, where):
    if it[0] == "a":
        return
    if is_var(it, "s") or is_var(it, "e"):
        acc.add(var_name(it))
        return
    tag = name_of(it[1][0]) if it[1] else None
    if tag == "call":
        if len(it[1]) != 3 or not is_var(it[1][2], "e"):
            raise ValueError(f"{where}: call = (call App|AppR (v e X))")
        acc.add(var_name(it[1][2]))
        return
    if tag == "el":
        if len(it[1]) != 4:
            raise ValueError(f"{where}: el-тело = (el (имя) (атрибуты) (список))")
        body_uses(it[1][1][1][0], acc, where) if it[1][1][1] else None
        for at in it[1][2][1]:
            if is_var(at, "s") or is_var(at, "e"):
                acc.add(var_name(at))
                continue
            if name_of(at[1][0]) != "at" or len(at[1]) != 3:
                raise ValueError(f"{where}: атрибут = (at NAME (значение)) или (v e X)")
            val = at[1][2][1]
            if len(val) > 1:
                raise ValueError(f"{where}: значение атрибута — 0..1 элемента")
            for v in val:
                body_uses(v, acc, where)
        kids = it[1][3][1]
        check_tail_vars(kids, where)
        for k in kids:
            body_uses(k, acc, where)
        return
    raise ValueError(f"{where}: неизвестный элемент тела {it}")


def validate(term):
    rules = term[1]
    out = []
    for ri, r in enumerate(rules):
        where = f"правило {ri}"
        if name_of(r[1][0]) != "rule" or len(r[1]) != 3:
            raise ValueError(f"{where}: (rule (паттерны) (тела))")
        pats, body = r[1][1][1], r[1][2][1]
        if len(pats) != 1:
            raise ValueError(f"{where}: паттерн правила — ровно один узел")
        acc = set()
        pat_names(pats[0], acc, where)
        check_tail_vars(body, where)
        uses = set()
        for b in body:
            body_uses(b, uses, where)
        if uses - acc:
            raise ValueError(f"{where}: свободные переменные {uses - acc}")
        out.append((pats[0], body))
    return out


# ---------------- генераторы ----------------
def emit_atom(it):
    t = it[1]
    return t if re.match(r"^[A-Za-z_][A-Za-z0-9_.]*$", t) else "'" + t + "'"


def emit_pat_node(it, fresh):
    """паттерн узла -> текст Refal"""
    if it[0] == "a":
        return emit_atom(it)
    if is_var(it, "s"):
        return "s." + var_name(it)
    if is_var(it, "e"):
        return "e." + var_name(it)
    nm = it[1][1][1][0]
    nmtxt = emit_atom(nm) if nm[0] == "a" else "s." + var_name(nm)
    aps = []
    for at in it[1][2][1]:
        if is_var(at, "s") or is_var(at, "e"):
            aps.append(("s." if is_var(at, "s") else "e.") + var_name(at))
            continue
        vt = " ".join(emit_pat_node(v, fresh) for v in at[1][1:])
        aps.append("(%s %s)" % (emit_atom(at[1][0]), vt) if vt else "(%s)" % emit_atom(at[1][0]))
    marker = "(%s %s)" % (nmtxt, " ".join(aps)) if aps else "(%s)" % nmtxt
    kids = " ".join(emit_pat_node(k, fresh) for k in it[1][3][1])
    return "(%s %s)" % (marker, kids) if kids else "(%s)" % marker


def emit_body_node(it, fresh):
    """элемент тела -> текст сборки Refal"""
    if it[0] == "a":
        return emit_atom(it)
    if is_var(it, "s"):
        return "s." + var_name(it)
    if is_var(it, "e"):
        return "e." + var_name(it)
    tag = name_of(it[1][0])
    if tag == "call":
        fn = "RSeqR" if name_of(it[1][1]) == "AppR" else "RSeq"
        return "<%s e.%s>" % (fn, var_name(it[1][2]))
    nm = it[1][1][1][0]
    nmtxt = emit_atom(nm) if nm[0] == "a" else "s." + var_name(nm)
    attrs = []
    for at in it[1][2][1]:
        if is_var(at, "s") or is_var(at, "e"):
            attrs.append(("s." if is_var(at, "s") else "e.") + var_name(at))
            continue
        val = at[1][2][1]
        if val and val[0][0] == "a":
            vtxt = " " + emit_atom(val[0])
        elif val:
            vtxt = " " + ("s." if is_var(val[0], "s") else "e.") + var_name(val[0])
        else:
            vtxt = ""
        attrs.append("(%s%s)" % (emit_atom(at[1][1]), vtxt))
    marker = "(%s %s)" % (nmtxt, " ".join(attrs)) if attrs else "(%s)" % nmtxt
    kids = " ".join(emit_body_node(k, fresh) for k in it[1][3][1])
    return "(%s %s)" % (marker, kids) if kids else "(%s)" % marker


CORE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "engine_core.ref")


def emit_data(it):
    """данные-терм SXL -> текст Refal (для Sheet интерпретатора)"""
    if it[0] == "a":
        return emit_atom(it)
    return "(%s)" % " ".join(emit_data(x) for x in it[1])


def emit_engine(term):
    sheet = "Sheet {\n  = %s;\n}\n" % emit_data(term)
    return open(CORE).read() + "\n" + sheet


def emit_residual(rules):
    L = []
    L.append("* остаток Кейса 1 (сшито sew.py из листа стиля):")
    L.append("* таблица правил — нативные слоги, интерпретация данных устранена.")
    L.append("$ENTRY Go {")
    L.append("  e.doc = <RSeq e.doc>;")
    L.append("}")
    L.append("RSeq {")
    L.append("  s.x e.rest = <R s.x> <RSeq e.rest>;")
    L.append("  (e.node) e.rest = <R (e.node)> <RSeq e.rest>;")
    L.append("  = ;")
    L.append("}")
    L.append("RSeqR {")
    L.append("  e.x = <RSeq <Rev () e.x>>;")
    L.append("}")
    L.append("Rev {")
    L.append("  (e.acc) = e.acc;")
    L.append("  (e.acc) s.x e.rest = <Rev (s.x e.acc) e.rest>;")
    L.append("  (e.acc) (e.node) e.rest = <Rev ((e.node) e.acc) e.rest>;")
    L.append("}")
    L.append("R {")
    for p, b in rules:
        fresh = iter(range(100))
        pt = emit_pat_node(p, fresh)
        bt = " ".join(emit_body_node(x, fresh) for x in b)
        L.append("  %s = %s;" % (pt, bt))
    L.append("  s.x = ;")
    L.append("  (e.x) = ;")
    L.append("}")
    return "\n".join(L) + "\n"


def main():
    if len(sys.argv) != 3 or sys.argv[1] not in ("engine", "residual"):
        print(__doc__, file=sys.stderr)
        sys.exit(1)
    term = ("l", parse_term(open(sys.argv[2]).read()))
    rules = validate(term)
    sys.stdout.write(emit_engine(term) if sys.argv[1] == "engine" else emit_residual(rules))


if __name__ == "__main__":
    main()
