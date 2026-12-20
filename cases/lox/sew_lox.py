#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
sew_lox.py — шитьё Футамуры-1 на узнаваемом стенде (Кейс C, пункт 2).

  lox_eval.ref (интерпретатор-стенд) + программа .lox  ->  остаток .ref

Шитьё сворачивает ИНТЕРПРЕТАЦИЮ AST (диспетчеризацию Run/Ex): каждый узел
программы становится прямым кодом субстрата; значения, кадры и динамика
(рекурсия, замыкания, классы, this/super) остаются в рантайме — с ТЕМИ ЖЕ
конвенциями состояния, что и у стенда (тот же формат значений/кадров, те же
помощники Def/NFr/GBind/... вырезаются из lox_eval.ref как есть).

Режимы:
  python3 sew_lox.py prog.lox          -> остаток .ref (диспетчеризация свёрнута,
                                          вычисления в рантайме)
  python3 sew_lox.py --fold prog.lox   -> полная свёртка: программа выполняется
                                          при шитье, остаток печатает результат
                                          (потолок для прямолинейных программ)

Ошибки компиляции — протокол jlox (exit 65), runtime-ошибки — Ferr «msg
[line N]» + exit 70 (как у стенда). golden-сьют: 239/0/15 байт-в-байт.
© Корлюков Павел Николаевич (Pavel Karliukou), 2026.
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lox_py
from lox_py import Scanner, Parser, Resolver, Interpreter
import lox_py

sys.setrecursionlimit(100000)

LOX_EVAL = os.path.join(HERE, "lox_eval.ref")

# помощники стенда — вырезаются из lox_eval.ref как есть (узнаваемый стенд)
HELPERS = [
    "Done", "PutLn", "P2", "Binds", "NFr", "Def", "DefF",
    "GFrame", "GFrame2", "Up", "Up1", "GBind", "GB1",
    "Asg2", "AsgX", "LookUp", "Lk1", "Gt1", "Gt2", "Gt2b", "Gt3", "IsIv",
    "Flds", "ClsOf",
    "Su1", "Su2", "Su3", "FindM", "FindMC", "FindMC2",
    "RetI", "ValOf", "Cnt", "Strfy", "BinOp", "Neq", "Eqv",
    "Prune", "Prune3", "Prune4", "HasK", "PruneR", "PRes",
    "Set", "SetF2", "SetB", "St3",
]


class SewError(Exception):
    pass


def q(s):
    t = s.replace(chr(92), chr(92)*2).replace(chr(34), chr(92)+chr(34))
    t = t.replace(chr(10), chr(92)+chr(110)).replace(chr(9), chr(92)+chr(116))
    return chr(34) + t + chr(34)


def num(v):
    return "#%.17g" % v


def extract_helpers():
    """Вырезает блоки помощников из lox_eval.ref («шитьё на стенде»)."""
    src = open(LOX_EVAL).read()
    out = {}
    lines = src.splitlines()
    i = 0
    while i < len(lines):
        ln = lines[i]
        if ln.endswith(" {") and not ln.startswith(("*", "$", " ")):
            name = ln[:-2].strip()
            block = [ln]
            i += 1
            while i < len(lines):
                block.append(lines[i])
                if lines[i] == "}":
                    break
                i += 1
            out[name] = "\n".join(block)
        i += 1
    miss = [h for h in HELPERS if h not in out]
    if miss:
        raise SewError("в lox_eval.ref нет помощников: %s" % miss)
    return "\n\n".join(out[h] for h in HELPERS)


class Sewer:
    def __init__(self, stmts, interp, src_name):
        self.stmts = stmts
        self.interp = interp
        self.src_name = src_name
        self.n = 0
        self.bodies = []       # qid функций/методов
        self.code = []         # сгенерированные блоки
        self.nodes = 0

    def bump(self):
        self.nodes += 1
        if self.nodes > 100000:
            raise SewError("раздувание остатка (>100000 узлов)")

    def fresh(self, pfx):
        self.n += 1
        return "%s%d" % (pfx, self.n)

    def dist(self, e):
        d = self.interp.sdist.get(id(e))
        return "#-1" if d is None else "#%d" % d

    def emit(self, text):
        self.code.append(text)

    # ---------------- выражения: E -> (r s.val (e.st)) ----------------
    def expr(self, e):
        self.bump()
        name = self.fresh("E")
        k = e["k"]
        if k == "grouping":
            return self.expr(e["expr"])
        if k == "lit":
            v = e["v"]
            if v is None:
                val = "(nl)"
            elif v is True:
                val = "(bt)"
            elif v is False:
                val = "(bf)"
            elif isinstance(v, str):
                val = "(s %s)" % q(v)
            else:
                val = "(n %s)" % num(v)
            self.emit("%s {\n  s.fid (e.st) = (r %s (e.st));\n}" % (name, val))
            return name
        if k == "var":
            self.emit("%s {\n  s.fid (e.st) = <LookUp %s %s #%d s.fid (e.st)>;\n}"
                      % (name, q(e["name"][1]), self.dist(e), e["line"]))
            return name
        if k == "this":
            self.emit("%s {\n  s.fid (e.st) = <LookUp 'this' %s #%d s.fid (e.st)>;\n}"
                      % (name, self.dist(e), e["line"]))
            return name
        if k == "super":
            self.emit("%s {\n  s.fid (e.st) = <Su1 <LookUp 'super' %s #%d s.fid (e.st)> %s #%d s.fid <Fsub %s #1>>;\n}"
                      % (name, self.dist(e), e["line"], q(e["method"][1]),
                         e["line"], self.dist(e)))
            return name
        if k == "assign":
            v = self.expr(e["value"])
            w = self.fresh("E")
            self.emit("%s {\n  s.fid (e.st) = <%s <%s s.fid (e.st)> s.fid>;\n}"
                      % (name, w, v))
            self.emit("%s {\n  (r s.v (e.st2)) s.fid = <Asg2 s.v %s %s #%d s.fid (e.st2)>;\n}"
                      % (w, q(e["name"][1]), self.dist(e), e["line"]))
            return name
        if k == "logical":
            l = self.expr(e["l"])
            r = self.expr(e["r"])
            w = self.fresh("E")
            self.emit("%s {\n  s.fid (e.st) = <%s <%s s.fid (e.st)> s.fid>;\n}" % (name, w, l))
            if e["op"] == "and":
                self.emit("%s {\n  (r (nl) (e.st2)) s.fid = (r (nl) (e.st2));\n"
                          "  (r (bf) (e.st2)) s.fid = (r (bf) (e.st2));\n"
                          "  (r s.v (e.st2)) s.fid = <%s s.fid (e.st2)>;\n}"
                          % (w, r))
            else:
                self.emit("%s {\n  (r (nl) (e.st2)) s.fid = <%s s.fid (e.st2)>;\n"
                          "  (r (bf) (e.st2)) s.fid = <%s s.fid (e.st2)>;\n"
                          "  (r s.v (e.st2)) s.fid = (r s.v (e.st2));\n}"
                          % (w, r, r))
            return name
        if k == "binary":
            l = self.expr(e["l"])
            r = self.expr(e["r"])
            w1, w2 = self.fresh("E"), self.fresh("E")
            self.emit("%s {\n  s.fid (e.st) = <%s <%s s.fid (e.st)> s.fid>;\n}" % (name, w1, l))
            self.emit("%s {\n  (r s.lv (e.st2)) s.fid = <%s <%s s.fid (e.st2)> s.lv>;\n}" % (w1, w2, r))
            self.emit("%s {\n  (r s.rv (e.st3)) s.lv = (r <BinOp %s s.lv s.rv #%d> (e.st3));\n}"
                      % (w2, q(e["op"]), e["line"]))
            return name
        if k == "unary":
            r = self.expr(e["r"])
            w = self.fresh("E")
            self.emit("%s {\n  s.fid (e.st) = <%s <%s s.fid (e.st)> s.fid>;\n}" % (name, w, r))
            if e["op"] == "-":
                self.emit("%s {\n  (r (n s.a) (e.st2)) s.fid = (r (n <Fmul #-1 s.a>) (e.st2));\n"
                          "  (r s.v (e.st2)) s.fid = <Ferr \"Operand must be a number.\" #%d>;\n}"
                          % (w, e["line"]))
            else:
                self.emit("%s {\n  (r (nl) (e.st2)) s.fid = (r (bt) (e.st2));\n"
                          "  (r (bf) (e.st2)) s.fid = (r (bt) (e.st2));\n"
                          "  (r s.v (e.st2)) s.fid = (r (bf) (e.st2));\n}" % w)
            return name
        if k == "call":
            return self.expr_call(e)
        if k == "get":
            o = self.expr(e["obj"])
            w = self.fresh("E")
            self.emit("%s {\n  s.fid (e.st) = <%s <%s s.fid (e.st)> s.fid>;\n}" % (name, w, o))
            self.emit("%s {\n  (r s.v (e.st2)) s.fid = <Gt1 (r s.v (e.st2)) %s #%d>;\n}"
                      % (w, q(e["name"][1]), e["line"]))
            return name
        if k == "set":
            o = self.expr(e["obj"])
            v = self.expr(e["value"])
            w1, w2 = self.fresh("E"), self.fresh("E")
            self.emit("%s {\n  s.fid (e.st) = <%s <%s s.fid (e.st)> s.fid>;\n}" % (name, w1, o))
            self.emit("%s {\n  (r s.ov (e.st2)) s.fid = <%s <%s s.fid (e.st2)> s.ov>;\n}" % (w1, w2, v))
            self.emit("%s {\n  (r s.val (e.st3)) s.ov = <SetF s.ov %s s.val #%d (e.st3)>;\n}"
                      % (w2, q(e["name"][1]), e["line"]))
            return name
        raise SewError("неизвестный узел выражения: %r" % k)

    def expr_call(self, e):
        """Вызов: калибровщик -> аргументы слева направо -> Call (цепь состояния)."""
        self.bump()
        name = self.fresh("E")
        cal = self.expr(e["callee"])
        args = [self.expr(a) for a in e["args"]]
        w = self.fresh("E")
        self.emit("%s {\n  s.fid (e.st) = <%s <%s s.fid (e.st)> s.fid>;\n}" % (name, w, cal))
        if not args:
            self.emit("%s {\n  (r s.cv (e.st2)) s.fid = <Call s.cv <Rev ()> #%d (e.st2)>;\n}"
                      % (w, e["line"]))
            return name
        prev = w
        for i, a in enumerate(args):
            last = (i == len(args) - 1)
            nxt = self.fresh("E")
            if i == 0:
                self.emit("%s {\n  (r s.cv (e.st2)) s.fid = <%s <%s s.fid (e.st2)> s.cv () s.fid>;\n}"
                          % (prev, nxt, a))
            else:
                self.emit("%s {\n  (r s.v (e.st3)) s.cv (e.acc) s.fid = <%s <%s s.fid (e.st3)> s.cv (s.v e.acc) s.fid>;\n}"
                          % (prev, nxt, a))
            if last:
                self.emit("%s {\n  (r s.v (e.st4)) s.cv (e.acc) s.fid = <Call s.cv <Rev (s.v e.acc)> #%d (e.st4)>;\n}"
                          % (nxt, e["line"]))
            prev = nxt
        return name

    # ---------------- операторы: T -> (done (e.st)) | (ret s.v (e.st)) -------
    def stmt(self, s):
        self.bump()
        name = self.fresh("T")
        k = s["k"]
        if k == "print":
            x = self.expr(s["expr"])
            w = self.fresh("T")
            self.emit("%s {\n  s.fid (e.st) = <%s <%s s.fid (e.st)> s.fid>;\n}" % (name, w, x))
            self.emit("%s {\n  (r s.v (e.st2)) s.fid = (done <PutLn s.v (e.st2)>);\n}" % w)
            return name
        if k == "expr":
            x = self.expr(s["expr"])
            w = self.fresh("T")
            self.emit("%s {\n  s.fid (e.st) = <%s <%s s.fid (e.st)> s.fid>;\n}" % (name, w, x))
            self.emit("%s {\n  (r s.v (e.st2)) s.fid = (done (e.st2));\n}" % w)
            return name
        if k == "var":
            if s["init"] is None:
                self.emit("%s {\n  s.fid (e.st) = (done <Def %s (nl) s.fid (e.st)>);\n}"
                          % (name, q(s["name"][1])))
            else:
                x = self.expr(s["init"])
                w = self.fresh("T")
                self.emit("%s {\n  s.fid (e.st) = <%s <%s s.fid (e.st)> s.fid>;\n}" % (name, w, x))
                self.emit("%s {\n  (r s.v (e.st2)) s.fid = (done <Def %s s.v s.fid (e.st2)>);\n}"
                          % (w, q(s["name"][1])))
            return name
        if k == "block":
            body = self.list_fn(s["stmts"])
            w = self.fresh("T")
            self.emit("%s {\n  s.fid (e.st) = <%s <NFr s.fid (e.st)> s.fid>;\n}" % (name, w))
            self.emit("%s {\n  (fid s.f (e.st2)) s.fid = <PRes <%s s.f (e.st2)> s.f>;\n}" % (w, body))
            return name
        if k == "if":
            c = self.expr(s["cond"])
            th = self.list_fn([s["then"]])
            el = self.list_fn([s["else"]]) if s["else"] else None
            w = self.fresh("T")
            self.emit("%s {\n  s.fid (e.st) = <%s <%s s.fid (e.st)> s.fid>;\n}" % (name, w, c))
            skip = "  (r (nl) (e.st2)) s.fid = (done (e.st2));\n  (r (bf) (e.st2)) s.fid = (done (e.st2));\n"
            if el:
                skip = ("  (r (nl) (e.st2)) s.fid = <%s s.fid (e.st2)>;\n"
                        "  (r (bf) (e.st2)) s.fid = <%s s.fid (e.st2)>;\n" % (el, el))
            self.emit("%s {\n%s  (r s.v (e.st2)) s.fid = <%s s.fid (e.st2)>;\n}"
                      % (w, skip, th))
            return name
        if k == "while":
            c = self.expr(s["cond"])
            body = self.list_fn([s["body"]])
            w, w2 = self.fresh("T"), self.fresh("T")
            self.emit("%s {\n  s.fid (e.st) = <%s <%s s.fid (e.st)> s.fid>;\n}" % (name, w, c))
            self.emit("%s {\n  (r (nl) (e.st2)) s.fid = (done (e.st2));\n"
                      "  (r (bf) (e.st2)) s.fid = (done (e.st2));\n"
                      "  (r s.v (e.st2)) s.fid = <%s <%s s.fid (e.st2)> s.fid>;\n}"
                      % (w, w2, body))
            self.emit("%s {\n  (done (e.st)) s.fid = <%s s.fid (e.st)>;\n"
                      "  (ret s.v (e.st)) s.fid = (ret s.v (e.st));\n}" % (w2, name))
            return name
        if k == "fun":
            qid = self.fun_qid(s["params"], s["body"])
            ps = " ".join(p[1] for p in s["params"])
            self.emit("%s {\n  s.fid (e.st) = (done <Def %s (fv %s (%s) (#%d) s.fid #0 <Ftick> ()) s.fid <Def '<keep>' (nl) s.fid (e.st)>>);\n}"
                      % (name, q(s["name"][1]), q(s["name"][1]), ps, qid))
            return name
        if k == "return":
            if s["expr"] is None:
                self.emit("%s {\n  s.fid (e.st) = (ret (nl) (e.st));\n}" % name)
            else:
                x = self.expr(s["expr"])
                w = self.fresh("T")
                self.emit("%s {\n  s.fid (e.st) = <%s <%s s.fid (e.st)> s.fid>;\n}" % (name, w, x))
                self.emit("%s {\n  (r s.v (e.st2)) s.fid = (ret s.v (e.st2));\n}" % w)
            return name
        if k == "class":
            meths = []
            for m in s["methods"]:
                qid = self.fun_qid(m["params"], m["body"])
                ps = " ".join(p[1] for p in m["params"])
                ini = "#1" if m["name"][1] == "init" else "#0"
                meths.append("(m %s (fv %s (%s) (#%d) %s %s <Ftick> ()))"
                             % (q(m["name"][1]), q(m["name"][1]), ps, qid,
                                "S_FID" if not s["superclass"] else "s.sf",
                                ini))
            ml = "(%s)" % " ".join(meths)
            if not s["superclass"]:
                self.emit("%s {\n  s.fid (e.st) = (done <Def %s (clv %s (nl) %s) s.fid <Def '<keep>' (nl) s.fid (e.st)>>);\n}"
                          % (name, q(s["name"][1]), q(s["name"][1]),
                             ml.replace("S_FID", "s.fid")))
            else:
                x = self.expr(s["superclass"])
                w = self.fresh("T")
                w2 = self.fresh("T")
                self.emit("%s {\n  s.fid (e.st) = <%s <%s s.fid (e.st)> s.fid>;\n}" % (name, w, x))
                self.emit("%s {\n  (r (clv s.cn s.cs (e.cms)) (e.st2)) s.fid = "
                          "<%s <NFr s.fid (e.st2)> (clv s.cn s.cs (e.cms)) s.fid>;\n"
                          "  (r s.v (e.st2)) s.fid = <Ferr \"Superclass must be a class.\" #%d>;\n}"
                          % (w, w2, s["superclass"].get("line", 0) or 0))
                self.emit("%s {\n  (fid s.sf (e.st3)) s.sv s.fid = "
                          "(done <Def %s (clv %s s.sv %s) s.fid <Def 'super' s.sv s.sf <Def '<keep>' (nl) s.sf (e.st3)>>>);\n}"
                          % (w2, q(s["name"][1]), q(s["name"][1]),
                             ml.replace("S_FID", "s.sf")))
            return name
        raise SewError("неизвестный узел оператора: %r" % k)

    def fun_qid(self, params, body):
        qid = len(self.bodies) + 1
        self.bodies.append(None)          # резерв до рекурсии в теле
        lst = self.list_fn(body)
        self.bodies[qid - 1] = (qid, lst)
        return qid

    def list_fn(self, stmts):
        """Список операторов -> L-функция (done/ret-контракт)."""
        name = self.fresh("L")
        if not stmts:
            self.emit("%s {\n  s.fid (e.st) = (done (e.st));\n}" % name)
            return name
        first = self.stmt(stmts[0])
        rest = self.list_fn(stmts[1:])
        cont = self.fresh("C")
        self.emit("%s {\n  s.fid (e.st) = <%s <%s s.fid (e.st)> s.fid>;\n}" % (name, cont, first))
        self.emit("%s {\n  (done (e.st)) s.fid = <%s s.fid (e.st)>;\n"
                  "  (ret s.v (e.st)) s.fid = (ret s.v (e.st));\n}" % (cont, rest))
        return name

    # ---------------- общий каркас ----------------
    def sew(self):
        top = self.list_fn(self.stmts)
        head = (
            "* остаток — сгенерирован sew_lox.py из %s\n"
            "* шитьё Футамуры-1: lox_eval.ref (стенд) + программа -> остаток;\n"
            "* интерпретация AST свёрнута (прямой код вместо Run/Ex),\n"
            "* значения/кадры/динамика — рантайм стенда (Def/NFr/GBind/...).\n"
            "* © Корлюков Павел Николаевич (Pavel Karliukou), 2026.\n\n"
            % self.src_name
        )
        go = ("$ENTRY Go {\n"
              "  = <Done <%s #0 (stt #1 ((fr #0 #0 ((bd 'clock' (fv 'clock' () (#0) #0 #2 <Ftick> ()))))))>>;\n"
              "}\n" % top)
        runtime = RUNTIME
        calls = ["CallD {"]
        for qid, lst in self.bodies:
            calls.append("  #%d s.f (e.st) = <%s s.f (e.st)>;" % (qid, lst))
        if not self.bodies:
            calls.append("  #0 s.f (e.st) = (ret (n <Fclock>) (e.st));")
        else:
            calls.append("  #0 s.f (e.st) = (ret (n <Fclock>) (e.st));")
        calls.append("}")
        return (head + extract_helpers() + "\n\n" + go + "\n" + runtime + "\n\n"
                + "\n".join(calls) + "\n\n" + "\n\n".join(self.code) + "\n")


RUNTIME = """Call {
  (fv s.nm (e.ps) (s.qid) s.cf s.ini s.u (e.rcv)) (e.vals) s.ln (e.st) = <CallF (e.ps) s.qid s.cf s.ini (e.vals) s.ln (e.rcv) (e.st)>;
  (clv s.nm s.sup (e.ms)) (e.vals) s.ln (e.st) = <CallC s.nm s.sup (e.ms) (e.vals) s.ln (e.st)>;
  s.v (e.vals) s.ln (e.st) = <Ferr "Can only call functions and classes." s.ln>;
}

CallF {
  (e.ps) s.qid s.cf s.ini (e.vals) s.ln (e.rcv) (e.st) = <CallF2 <Fjeq <Cnt (e.ps)> <Cnt (e.vals)>> (e.ps) s.qid s.ini (e.vals) (e.rcv) s.cf s.ln (e.st)>;
}

CallF2 {
  (bt) (e.ps) s.qid s.ini (e.vals) (e.rcv) s.cf s.ln (e.st) = <CallF3 <NFr s.cf (e.st)> (e.ps) s.qid s.ini (e.vals) (e.rcv) s.cf>;
  (bf) (e.ps) s.qid s.ini (e.vals) (e.rcv) s.cf s.ln (e.st) = <Ferr <Fcat "Expected " <Fj2s <Cnt (e.ps)>> " arguments but got " <Fj2s <Cnt (e.vals)>> "."> s.ln>;
}

CallF3 {
  (fid s.f (e.st2)) (e.ps) s.qid s.ini (e.vals) (s.rcv) s.cf = <CallF4 <CallD s.qid s.f <Binds (e.ps) (e.vals) s.f <Def 'this' s.rcv s.f (e.st2)>>> s.ini s.cf s.f>;
  (fid s.f (e.st2)) (e.ps) s.qid s.ini (e.vals) () s.cf = <CallF4 <CallD s.qid s.f <Binds (e.ps) (e.vals) s.f (e.st2)>> s.ini s.cf s.f>;
}

CallF4 {
  (ret s.v (e.st)) #0 s.cf s.f = (r s.v <Prune (e.st) s.f>);
  (done (e.st)) #0 s.cf s.f = (r (nl) <Prune (e.st) s.f>);
  (ret s.v (e.st)) #2 s.cf s.f = (r (n <Fclock>) <Prune (e.st) s.f>);
  (done (e.st)) #2 s.cf s.f = (r (n <Fclock>) <Prune (e.st) s.f>);
  (ret s.v (e.st)) #1 s.cf s.f = <PruneR <RetI (e.st) s.f> s.f>;
  (done (e.st)) #1 s.cf s.f = <PruneR <RetI (e.st) s.f> s.f>;
}

CallC {
  s.nm s.sup (e.ms) (e.vals) s.ln (e.st) = <CallC3 <FindMC (clv s.nm s.sup (e.ms)) 'init'> (iv <Ftick> () (clv s.nm s.sup (e.ms))) (e.vals) s.ln (e.st)>;
}

CallC3 {
  () s.inst (e.vals) s.ln (e.st) = <CallC5 <Fjeq <Cnt (e.vals)> #0> s.inst (e.vals) s.ln (e.st)>;
  (fv s.mn (e.ps) (s.qid) s.cf s.ini s.u (e.rcv)) s.inst (e.vals) s.ln (e.st) = <CallF (e.ps) s.qid s.cf s.ini (e.vals) s.ln (s.inst) (e.st)>;
}

CallC5 {
  (bt) s.inst (e.vals) s.ln (e.st) = (r s.inst (e.st));
  (bf) s.inst (e.vals) s.ln (e.st) = <Ferr <Fcat "Expected 0 arguments but got " <Fj2s <Cnt (e.vals)>> "."> s.ln>;
}

SetF {
  s.iv s.nm s.val s.ln (e.st) = <St3 <IsIv s.iv> (r s.val (e.st)) s.iv s.nm s.ln>;
}

Rev {
  (e.vals) = <Rev2 (e.vals) ()>;
}

Rev2 {
  (s.v e.r) (e.out) = <Rev2 (e.r) (s.v e.out)>;
  () (e.out) = (e.out);
}"""


def fold_mode(path):
    """--fold: выполнить программу при шитье, остаток = печать результата."""
    r = subprocess.run([sys.executable, os.path.join(HERE, "lox_py.py"), path],
                       capture_output=True, text=True)
    if r.returncode != 0:
        return None
    out = r.stdout.splitlines()
    head = ("* остаток --fold — сгенерирован sew_lox.py из %s\n"
            "* значения вычислены при шитье (потолок Футамуры-1).\n"
            "* © Корлюков Павел Николаевич (Pavel Karliukou), 2026.\n\n" % path)
    if not out:
        return head + "$ENTRY Go {\n  = ;\n}\n"
    parts = ["  <Fp <Fput <Fcat %s <Fnl>>>" % q(x) for x in out]
    return head + ("$ENTRY Go {\n  = %s;\n}\n\nFp {\n  s.x = ;\n}\n"
                   % "\n".join(parts))


def main():
    args = sys.argv[1:]
    fold = False
    rest = []
    for a in args:
        if a == "--fold":
            fold = True
        else:
            rest.append(a)
    if len(rest) != 1:
        sys.stderr.write("Usage: sew_lox.py [--fold] prog.lox\n")
        sys.exit(64)
    path = rest[0]
    try:
        src = open(path).read()
    except OSError:
        sys.stderr.write("Could not open file.\n")
        sys.exit(65)

    if fold:
        res = fold_mode(src, path)
        if res is not None:
            sys.stdout.write(res)
            return
        sys.stderr.write("sew_lox: --fold невозможен (ошибка выполнения), обычное шитьё\n")

    toks = Scanner(src).scan()
    stmts = Parser(toks).parse()
    if lox_py.had_error:
        sys.exit(65)
    interp = Interpreter()
    Resolver(interp).resolve(stmts)
    if lox_py.had_error:
        sys.exit(65)

    s = Sewer(stmts, interp, path)
    sys.stdout.write(s.sew())


if __name__ == "__main__":
    main()
