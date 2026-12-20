#!/usr/bin/env python3
# Патч: Ftick/Fdeep в субстрат + правки lox_eval.ref (if/else, uid fv, clock, -0, арность init).
import re

# ---------- 1) refal2c.py: bi_Ftick + bi_Fdeep ----------
p = '/home/user/karliukou_double/bench/refal2c/refal2c.py'
src = open(p).read()

anchor = 'static T *bi_Ftick'
if anchor not in src:
    i = src.index('static T *bi_Fdump(T *a) {')
    j = src.index('\n}\n', i) + 3
    ins = '''static int teq(T *a, T *b);
static int dcmp(T *a, T *b) {
    if (a->kind != b->kind || a->name != b->name) return 0;
    if (a->kind == 'b') return teq(a->sub, b->sub);
    return 1;
}
static T *bi_Fdeep(T *a) {
    int e = (a->sib && dcmp(a, a->sib));
    return mk('b', 0, mk('s', intern(e ? "bt" : "bf", 2), 0));
}
static double tick_n = 0;
static T *bi_Ftick(T *a) { (void)a; return mknum(++tick_n); }
'''
    src = src[:j] + ins + src[j:]

if '"Fdeep"' not in src:
    src = src.replace('"Fgt", "Fge", "Fdump"}', '"Fgt", "Fge", "Fdump", "Fdeep", "Ftick"}')

if 'bi_Fdeep(args)' not in src:
    src = src.replace('if (!strcmp(fname, "Fdump")) return bi_Fdump(args);',
                      'if (!strcmp(fname, "Fdump")) return bi_Fdump(args);\n'
                      '        if (!strcmp(fname, "Fdeep")) return bi_Fdeep(args);\n'
                      '        if (!strcmp(fname, "Ftick")) return bi_Ftick(args);')

open(p, 'w').write(src)
print('refal2c.py: Ftick/Fdeep ok')

# ---------- 2) lox_eval.ref ----------
p = '/home/user/karliukou_double/bench/lox/lox_eval.ref'
src = open(p).read()
n = 0
def rep(a, b, cnt=1):
    global src, n
    assert src.count(a) == cnt, 'BAD COUNT %d for %r' % (src.count(a), a[:70])
    src = src.replace(a, b)
    n += 1

# A. RunIf: верная 5-клаузная логика
rep("""RunIf {
  (r (nl) (e.st)) (e.t) (e.e) (e.rest) s.fid = <Run (e.rest) s.fid (e.st)>;
  (r (bf) (e.st)) (e.t) (e.e) (e.rest) s.fid = <Run (e.rest) s.fid (e.st)>;
  (r s.v (e.st)) (e.t) () (e.rest) s.fid = <RunA1 <Run (e.t) s.fid (e.st)> (e.rest) s.fid>;
  (r s.v (e.st)) (e.t) (e.e) (e.rest) s.fid = <RunA1 <Run (e.e) s.fid (e.st)> (e.rest) s.fid>;
}""", """RunIf {
  (r (nl) (e.st)) (e.t) () (e.rest) s.fid = <Run (e.rest) s.fid (e.st)>;
  (r (bf) (e.st)) (e.t) () (e.rest) s.fid = <Run (e.rest) s.fid (e.st)>;
  (r (nl) (e.st)) (e.t) (e.e) (e.rest) s.fid = <RunA1 <Run (e.e) s.fid (e.st)> (e.rest) s.fid>;
  (r (bf) (e.st)) (e.t) (e.e) (e.rest) s.fid = <RunA1 <Run (e.e) s.fid (e.st)> (e.rest) s.fid>;
  (r s.v (e.st)) (e.t) (e.e) (e.rest) s.fid = <RunA1 <Run (e.t) s.fid (e.st)> (e.rest) s.fid>;
}""")

# B. унарный минус: знак, а не вычитание (иначе -0 -> +0)
rep("'-' s.a s.ln (e.st) = (r (n <Fsub #0 s.a>) (e.st));",
    "'-' s.a s.ln (e.st) = (r (n <Fmul #-1 s.a>) (e.st));")

# C. uid у fv: Ftick в каждое построение
rep("(fv s.nm (e.ps) (e.bd) s.fid #0) s.fid (e.st)>>;",
    "(fv s.nm (e.ps) (e.bd) s.fid #0 <Ftick>) s.fid (e.st)>>;")
rep("(m s.mnm (fv s.mnm (e.ps) (e.bd) s.mf <IsInit s.mnm>))",
    "(m s.mnm (fv s.mnm (e.ps) (e.bd) s.mf <IsInit s.mnm> <Ftick>))")
rep("(r (fv 'fn' (e.ps) (e.bd) s.fid #0) (e.st));",
    "(r (fv 'fn' (e.ps) (e.bd) s.fid #0 <Ftick>) (e.st));")

# D. паттерны fv: 7 содержимых (+ s.u)
rep("(fv s.nm (e.ps) (e.bd) s.cf s.ini) (e.vals) s.ln (e.st) = <CallF",
    "(fv s.nm (e.ps) (e.bd) s.cf s.ini s.u) (e.vals) s.ln (e.st) = <CallF")
rep("(fv s.mn (e.ps) (e.bd) s.cf s.ini) s.inst s.nm s.ln (e.st) = <Gt4 <NFr s.cf (e.st)> (e.ps) (e.bd) s.ini s.inst>;",
    "(fv s.mn (e.ps) (e.bd) s.cf s.ini s.u) s.inst s.nm s.ln (e.st) = <Gt4 <NFr s.cf (e.st)> (e.ps) (e.bd) s.ini s.inst s.mn>;")
rep("(fv s.mn (e.ps) (e.bd) s.cf s.ini) s.thv s.nm s.ln (e.st) = <Su4 <NFr s.cf (e.st)> (e.ps) (e.bd) s.ini s.thv>;",
    "(fv s.mn (e.ps) (e.bd) s.cf s.ini s.u) s.thv s.nm s.ln (e.st) = <Su4 <NFr s.cf (e.st)> (e.ps) (e.bd) s.ini s.thv s.mn>;")
rep("(fv s.nm (e.ps) (e.bd) s.f s.ini) = <Fcat \"<fn \" s.nm \">\">;",
    "(fv s.nm (e.ps) (e.bd) s.f s.ini s.u) = <Fcat \"<fn \" s.nm \">\">;")

# E. Gt4/Su4: имя метода + uid
rep("""Gt4 {
  (fid s.b (e.st2)) (e.ps) (e.bd) s.ini s.inst = (r (fv 'fn' (e.ps) (e.bd) s.b s.ini) <Def 'this' s.inst s.b (e.st2)>);
}""", """Gt4 {
  (fid s.b (e.st2)) (e.ps) (e.bd) s.ini s.inst s.mn = (r (fv s.mn (e.ps) (e.bd) s.b s.ini <Ftick>) <Def 'this' s.inst s.b (e.st2)>);
}""")
rep("""Su4 {
  (fid s.b (e.st2)) (e.ps) (e.bd) s.ini s.thv = (r (fv 'fn' (e.ps) (e.bd) s.b s.ini) <Def 'this' s.thv s.b (e.st2)>);
}""", """Su4 {
  (fid s.b (e.st2)) (e.ps) (e.bd) s.ini s.thv s.mn = (r (fv s.mn (e.ps) (e.bd) s.b s.ini <Ftick>) <Def 'this' s.thv s.b (e.st2)>);
}""")

# F. Eqv: хвост через Fdeep (identity классов/методов/инстансов-контента)
rep("  (iv s.i s.ff s.cls) (iv s.j s.ff2 s.cls2) = (bf);\n  s.a s.b = (bf);",
    "  (iv s.i s.ff s.cls) (iv s.j s.ff2 s.cls2) = (bf);\n  s.a s.b = <Fdeep s.a s.b>;")

# G. CallC3: арность конструктора без init
rep("""CallC3 {
  () s.inst (e.vals) s.ln (e.st) = (r s.inst (e.st));
  (fv s.mn (e.ps) (e.bd) s.cf s.ini) s.inst (e.vals) s.ln (e.st) = <CallC4 <NFr s.cf (e.st)> (e.ps) (e.bd) s.ini s.inst (e.vals) s.ln>;
}""", """CallC3 {
  () s.inst (e.vals) s.ln (e.st) = <CallC5 <Fjeq <Cnt (e.vals)> #0> s.inst (e.vals) s.ln (e.st)>;
  (fv s.mn (e.ps) (e.bd) s.cf s.ini s.u) s.inst (e.vals) s.ln (e.st) = <CallC4 <NFr s.cf (e.st)> (e.ps) (e.bd) s.ini s.inst (e.vals) s.ln>;
}

CallC5 {
  (bt) s.inst (e.vals) s.ln (e.st) = (r s.inst (e.st));
  (bf) s.inst (e.vals) s.ln (e.st) = <Ferr <Fcat "Expected 0 arguments but got " <Fj2s <Cnt (e.vals)>> "."> s.ln>;
}""")

# H. clock — глобальная нативная функция (jlox: Lox.java)
rep("(prog (e.stmts)) = <Done <Run (e.stmts) #0 (stt #1 ((fr #0 #0 ())))>>;",
    "(prog (e.stmts)) = <Done <Run (e.stmts) #0 (stt #1 ((fr #0 #0 ((bd 'clock' (fv 'clock' () () #0 #0 <Ftick>))))))>>;")

# I. чистка отладочных фолбэков
rep("""  ((fr s.f0 s.par (e.bd)) e.rest) s.fid = <GFrame (e.rest) s.fid>;
  () s.fid = <Ferr "GF-END" #1>;
  fr (e.t) = <Ferr "GF-FLAT-FR" #1>;
  ((fr s.a s.b)) (e.t) = <Ferr "GF-FRAME3" #1>;
  ((fr s.a s.b s.c s.d)) (e.t) = <Ferr "GF-FRAME5" #1>;
  (s.a e.r) s.fid = <Fw3 <Fdump (s.a e.r) s.fid>>;
  (e.x) s.fid = <Ferr "GF-CONTENT" #1>;
}

Fw3 {
  s.a s.b = <Ferr "GF-FLAT" #1>;
}""", """  ((fr s.f0 s.par (e.bd)) e.rest) s.fid = <GFrame (e.rest) s.fid>;
}""")
rep("""  (fb s.par (e.bd)) s.nm = <GB1 (e.bd) s.nm>;
  s.a s.b = <FdG <Fdump s.a s.b>>;
}

FdG {
  s.a s.b = <Ferr "GBIND-BAD" #1>;
}""", """  (fb s.par (e.bd)) s.nm = <GB1 (e.bd) s.nm>;
}""")
rep("""  () s.nm = (no);
  s.a s.b = <Fd1 <Fdump s.a s.b>>;
}

Fd1 {
  s.a s.b = <Ferr "GB1-BAD" #1>;
}""", """  () s.nm = (no);
}""")
rep("""  (r s.cv (e.st2)) (e.args) s.ln s.fid = <Ca2 <ExL (e.args) s.fid (e.st2)> s.cv s.ln>;
  s.a s.b s.c s.d = <Fd2 <Fdump s.a s.b s.c s.d>>;
}""", """  (r s.cv (e.st2)) (e.args) s.ln s.fid = <Ca2 <ExL (e.args) s.fid (e.st2)> s.cv s.ln>;
}""")
rep("""Fd2 {
  s.a s.b = <Ferr "BAD-ARGS" #1>;
}""", "")

open(p, 'w').write(src)
print('lox_eval.ref edits:', n)
