
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <time.h>
#include <pthread.h>

typedef struct T T;
struct T { T *sib, *sub, *fwd; const char *name; unsigned char kind; double num; };
static T *arena; static size_t arena_i, arena_n;

static T *mk(unsigned char kind, const char *name, T *sub) {
    if (arena_i >= arena_n) { fprintf(stderr, "arena overflow\n"); exit(2); }
    T *t = &arena[arena_i++];
    t->sib = 0; t->sub = sub; t->fwd = 0; t->name = name; t->kind = kind; t->num = 0;
    return t;
}

/* ---------- теневой стек корней GC ---------- */
#define UNBOUND ((T *)1)
static struct { T **p; int n; } RS[1 << 20];
static int rt;
static void rpush(T **p, int n) { RS[rt].p = p; RS[rt].n = n; rt++; }
static void rpop(int k) { rt -= k; }

/* ---------- интернирование строк (парсер XML и таблицы паттернов) ---------- */
static char *POOL; static size_t pool_i;
static const char *intern(const char *s, size_t n) {
    for (size_t o = 0; o < pool_i; ) {
        size_t l = strlen(POOL + o);
        if (l == n && !memcmp(POOL + o, s, n)) return POOL + o;
        o += l + 1;
    }
    if (pool_i + n + 2 > (size_t)1 << 20) { fprintf(stderr, "pool overflow\n"); exit(2); }
    char *p = POOL + pool_i;
    memcpy(p, s, n); p[n] = 0; pool_i += n + 1;
    return p;
}

/* ---------- числа: канон %.17g (равенство = указатель имени), вывод как JS ---------- */
static T *mkn(const char *canon) { T *t = mk('n', canon, 0); t->num = strtod(canon, 0); return t; }
static T *clone1(T *x) { T *t = mk(x->kind, x->name, x->sub); t->num = x->num; return t; }
static T *mknum(double v) {
    char buf[40]; snprintf(buf, sizeof buf, "%.17g", v);
    T *t = mk('n', intern(buf, strlen(buf)), 0); t->num = v; return t;
}
static const char *js_num(double v) {
    char buf[64], sci[64], digs[32];
    if (isnan(v)) return intern("NaN", 3);
    if (isinf(v)) return intern(v < 0 ? "-Infinity" : "Infinity", v < 0 ? 9 : 8);
    if (v == 0.0) return intern("0", 1);
    int neg = v < 0; double av = neg ? -v : v;
    if (av == floor(av) && av < 1e21) {
        snprintf(buf, sizeof buf, neg ? "-%.0f" : "%.0f", av);
        return intern(buf, strlen(buf));
    }
    int prec;
    for (prec = 1; prec <= 17; prec++) {
        snprintf(sci, sizeof sci, "%.*e", prec - 1, v);
        if (strtod(sci, 0) == v) break;
    }
    const char *p = sci;
    if (*p == '-') p++;
    int nd = 0;
    while (*p && *p != 'e') { if (*p >= '0' && *p <= '9') digs[nd++] = *p; p++; }
    int X = atoi(p + 1);
    digs[nd] = 0;
    while (nd > 1 && digs[nd - 1] == '0') digs[--nd] = 0;
    char *o = buf;
    if (neg) *o++ = '-';
    if (X >= -6 && X < 21) {
        if (X >= nd - 1) {
            memcpy(o, digs, nd); o += nd;
            for (int k = 0; k < X - (nd - 1); k++) *o++ = '0';
        } else if (X >= 0) {
            memcpy(o, digs, X + 1); o += X + 1;
            *o++ = '.';
            memcpy(o, digs + X + 1, nd - X - 1); o += nd - X - 1;
        } else {
            *o++ = '0'; *o++ = '.';
            for (int k = 0; k < -X - 1; k++) *o++ = '0';
            memcpy(o, digs, nd); o += nd;
        }
    } else {
        *o++ = digs[0];
        if (nd > 1) {
            *o++ = '.';
            memcpy(o, digs + 1, nd - 1); o += nd - 1;
        }
        o += sprintf(o, "e%s%d", X < 0 ? "-" : "+", X < 0 ? -X : X);
    }
    *o = 0;
    return intern(buf, strlen(buf));
}
static T *bi_Fadd(T *a) { return mknum(a->num + a->sib->num); }
static T *bi_Fsub(T *a) { return mknum(a->num - a->sib->num); }
static T *bi_Fmul(T *a) { return mknum(a->num * a->sib->num); }
static T *bi_Fdiv(T *a) { return mknum(a->num / a->sib->num); }
static T *bi_Fpow(T *a) { return mknum(pow(a->num, a->sib->num)); }
static T *bi_Fmod(T *a) { return mknum(fmod(a->num, a->sib->num)); }
static T *bi_Fnan(T *a) { (void)a; return mknum((double)NAN); }
static T *bi_Fn2s(T *a) { return mk('s', js_num(a->num), 0); }
static T *bi_Fnl(T *a) { (void)a; return mk('s', intern("\n", 1), 0); }
static T *bi_Fcat(T *a) {
    static char buf[65536]; size_t n = 0;
    for (T *x = a; x; x = x->sib) {
        const char *s = (x->kind == 'n') ? js_num(x->num) : x->name;
        size_t l = strlen(s);
        if (n + l >= sizeof buf) { fprintf(stderr, "Fcat: overflow\n"); exit(2); }
        memcpy(buf + n, s, l); n += l;
    }
    return mk('s', intern(buf, n), 0);
}

/* ---------- матчер ---------- */
typedef struct { unsigned char typ; const char *name; short bind, sub; } PNode;
enum { P_END, P_ATOM, P_SVAR, P_EVAR, P_SEQ, P_NUM };
static PNode PATS[] = {
    { P_SEQ, 0, -1, 2 },
    { P_END, 0, -1, -1 },
    { P_ATOM, "t", -1, -1 },
    { P_END, 0, -1, -1 }
};

static int teq(T *a, T *b) {
    while (a && b) {
        if (a->kind != b->kind || a->name != b->name) return 0;
        if (a->kind == 'b' && !teq(a->sub, b->sub)) return 0;
        a = a->sib; b = b->sib;
    }
    return a == b;
}

static int mlist(int i, T *v, T **bs, T **be) {
    for (;;) {
        PNode p = PATS[i];
        if (p.typ == P_END) return v == 0;
        if (p.typ == P_EVAR) {
            if (PATS[i + 1].typ == P_END) {
                /* e-переменная в хвосте списка — весь остаток, без перебора */
                if (be[p.bind] == UNBOUND) { bs[p.bind] = v; be[p.bind] = 0; }
                else if (!teq(bs[p.bind], be[p.bind])) return 0;
                return 1;
            }
            T *end = v;
            for (;;) {
                if (be[p.bind] == UNBOUND) {
                    bs[p.bind] = v; be[p.bind] = end;
                    if (mlist(i + 1, end, bs, be)) return 1;
                    be[p.bind] = UNBOUND;
                } else if (teq(bs[p.bind], be[p.bind]) && mlist(i + 1, end, bs, be)) return 1;
                if (!end) break;
                end = end->sib;
            }
            return 0;
        }
        if (!v) return 0;
        if (p.typ == P_ATOM) {
            if (v->kind != 's' || v->name != p.name) return 0;
        } else if (p.typ == P_NUM) {
            if (v->kind != 'n' || v->name != p.name) return 0;
        } else if (p.typ == P_SVAR) {
            if (v->kind != 's' && v->kind != 'n') return 0;
            if (be[p.bind] == UNBOUND) { bs[p.bind] = v; be[p.bind] = v->sib; }
            else if (bs[p.bind]->name != v->name) return 0;
        } else { /* P_SEQ */
            if (v->kind != 'b' || !mlist(p.sub, v->sub, bs, be)) return 0;
        }
        v = v->sib; i++;
    }
}

/* ---------- сборщик ---------- */
typedef struct { unsigned char typ; const char *name; short bind, sub; } BNode;
enum { B_END, B_ATOM, B_SVAR, B_EVAR, B_SEQ, B_CALL, B_CONST, B_NUM };
static T *call_fn(const char *fname, T *args);
static T *blist(int i, T **bs, T **be, T *tail);

static BNode BUILDS[] = {
    { B_CALL, "Fcat", -1, 12 },
    { B_CALL, "Fcat", -1, 20 },
    { B_CALL, "Fcat", -1, 38 },
    { B_CALL, "Fcat", -1, 56 },
    { B_CALL, "Fcat", -1, 69 },
    { B_CALL, "Fcat", -1, 82 },
    { B_CALL, "Fcat", -1, 95 },
    { B_CALL, "Fcat", -1, 108 },
    { B_CALL, "Fcat", -1, 121 },
    { B_CALL, "Fcat", -1, 128 },
    { B_CALL, "Fcat", -1, 136 },
    { B_END, 0, -1, -1 },
    { B_CALL, "Fn2s", -1, 15 },
    { B_CALL, "Fnl", -1, 19 },
    { B_END, 0, -1, -1 },
    { B_CONST, 0, 0, -1 },
    { B_END, 0, -1, -1 },
    { B_NUM, "0.5", -1, -1 },
    { B_END, 0, -1, -1 },
    { B_END, 0, -1, -1 },
    { B_CALL, "Fn2s", -1, 23 },
    { B_CALL, "Fnl", -1, 37 },
    { B_END, 0, -1, -1 },
    { B_CALL, "Fpow", -1, 25 },
    { B_END, 0, -1, -1 },
    { B_CONST, 0, 1, -1 },
    { B_CALL, "Fdiv", -1, 30 },
    { B_END, 0, -1, -1 },
    { B_NUM, "125", -1, -1 },
    { B_END, 0, -1, -1 },
    { B_CONST, 0, 2, -1 },
    { B_CONST, 0, 3, -1 },
    { B_END, 0, -1, -1 },
    { B_NUM, "1", -1, -1 },
    { B_END, 0, -1, -1 },
    { B_NUM, "3", -1, -1 },
    { B_END, 0, -1, -1 },
    { B_END, 0, -1, -1 },
    { B_CALL, "Fn2s", -1, 41 },
    { B_CALL, "Fnl", -1, 55 },
    { B_END, 0, -1, -1 },
    { B_CALL, "Fpow", -1, 43 },
    { B_END, 0, -1, -1 },
    { B_CONST, 0, 4, -1 },
    { B_CALL, "Fdiv", -1, 48 },
    { B_END, 0, -1, -1 },
    { B_NUM, "64", -1, -1 },
    { B_END, 0, -1, -1 },
    { B_CONST, 0, 5, -1 },
    { B_CONST, 0, 6, -1 },
    { B_END, 0, -1, -1 },
    { B_NUM, "1", -1, -1 },
    { B_END, 0, -1, -1 },
    { B_NUM, "3", -1, -1 },
    { B_END, 0, -1, -1 },
    { B_END, 0, -1, -1 },
    { B_CALL, "Fn2s", -1, 59 },
    { B_CALL, "Fnl", -1, 68 },
    { B_END, 0, -1, -1 },
    { B_CALL, "Fpow", -1, 61 },
    { B_END, 0, -1, -1 },
    { B_CONST, 0, 7, -1 },
    { B_CONST, 0, 8, -1 },
    { B_END, 0, -1, -1 },
    { B_NUM, "81", -1, -1 },
    { B_END, 0, -1, -1 },
    { B_NUM, "0.5", -1, -1 },
    { B_END, 0, -1, -1 },
    { B_END, 0, -1, -1 },
    { B_CALL, "Fn2s", -1, 72 },
    { B_CALL, "Fnl", -1, 81 },
    { B_END, 0, -1, -1 },
    { B_CALL, "Fdiv", -1, 74 },
    { B_END, 0, -1, -1 },
    { B_CONST, 0, 9, -1 },
    { B_CONST, 0, 10, -1 },
    { B_END, 0, -1, -1 },
    { B_NUM, "1", -1, -1 },
    { B_END, 0, -1, -1 },
    { B_NUM, "10000000", -1, -1 },
    { B_END, 0, -1, -1 },
    { B_END, 0, -1, -1 },
    { B_CALL, "Fn2s", -1, 85 },
    { B_CALL, "Fnl", -1, 94 },
    { B_END, 0, -1, -1 },
    { B_CALL, "Fpow", -1, 87 },
    { B_END, 0, -1, -1 },
    { B_CONST, 0, 11, -1 },
    { B_CONST, 0, 12, -1 },
    { B_END, 0, -1, -1 },
    { B_NUM, "10", -1, -1 },
    { B_END, 0, -1, -1 },
    { B_NUM, "21", -1, -1 },
    { B_END, 0, -1, -1 },
    { B_END, 0, -1, -1 },
    { B_CALL, "Fn2s", -1, 98 },
    { B_CALL, "Fnl", -1, 107 },
    { B_END, 0, -1, -1 },
    { B_CALL, "Fsub", -1, 100 },
    { B_END, 0, -1, -1 },
    { B_CONST, 0, 13, -1 },
    { B_CONST, 0, 14, -1 },
    { B_END, 0, -1, -1 },
    { B_NUM, "10", -1, -1 },
    { B_END, 0, -1, -1 },
    { B_NUM, "30", -1, -1 },
    { B_END, 0, -1, -1 },
    { B_END, 0, -1, -1 },
    { B_CALL, "Fn2s", -1, 111 },
    { B_CALL, "Fnl", -1, 120 },
    { B_END, 0, -1, -1 },
    { B_CALL, "Fadd", -1, 113 },
    { B_END, 0, -1, -1 },
    { B_CONST, 0, 15, -1 },
    { B_CONST, 0, 16, -1 },
    { B_END, 0, -1, -1 },
    { B_NUM, "0.10000000000000001", -1, -1 },
    { B_END, 0, -1, -1 },
    { B_NUM, "0.20000000000000001", -1, -1 },
    { B_END, 0, -1, -1 },
    { B_END, 0, -1, -1 },
    { B_CALL, "Fn2s", -1, 124 },
    { B_CALL, "Fnl", -1, 127 },
    { B_END, 0, -1, -1 },
    { B_CALL, "Fnan", -1, 126 },
    { B_END, 0, -1, -1 },
    { B_END, 0, -1, -1 },
    { B_END, 0, -1, -1 },
    { B_CALL, "Fn2s", -1, 131 },
    { B_CALL, "Fnl", -1, 135 },
    { B_END, 0, -1, -1 },
    { B_CONST, 0, 17, -1 },
    { B_END, 0, -1, -1 },
    { B_NUM, "16", -1, -1 },
    { B_END, 0, -1, -1 },
    { B_END, 0, -1, -1 },
    { B_CALL, "Fn2s", -1, 139 },
    { B_CALL, "Fnl", -1, 153 },
    { B_END, 0, -1, -1 },
    { B_CALL, "Fmul", -1, 141 },
    { B_END, 0, -1, -1 },
    { B_CONST, 0, 18, -1 },
    { B_CALL, "Fadd", -1, 146 },
    { B_END, 0, -1, -1 },
    { B_NUM, "4", -1, -1 },
    { B_END, 0, -1, -1 },
    { B_CONST, 0, 19, -1 },
    { B_CONST, 0, 20, -1 },
    { B_END, 0, -1, -1 },
    { B_NUM, "5", -1, -1 },
    { B_END, 0, -1, -1 },
    { B_NUM, "3", -1, -1 },
    { B_END, 0, -1, -1 },
    { B_END, 0, -1, -1 }
};

static T *CONSTS[21];
static const short CONST_SUB[21] = { 17, 28, 33, 35, 46, 51, 53, 64, 66, 77, 79, 90, 92, 103, 105, 116, 118, 133, 144, 149, 151 };
static void build_consts(void) {
    T *dbs[1] = {0}, *dbe[1]; dbe[0] = UNBOUND;
    for (int k = 0; k < 21; k++) CONSTS[k] = blist(CONST_SUB[k], dbs, dbe, 0);
}

static T *bnode(int i, T **bs, T **be) {
    BNode b = BUILDS[i];
    switch (b.typ) {
    case B_ATOM: return mk('s', b.name, 0);
    case B_NUM: return mkn(b.name);
    case B_SVAR: return bs[b.bind];
    case B_SEQ:  return mk('b', 0, blist(b.sub, bs, be, 0));
    case B_CONST: return CONSTS[b.bind];
    default: fprintf(stderr, "bnode %d\n", b.typ); exit(2);
    }
}

static T *blist(int i, T **bs, T **be, T *tail) {
    T *head = 0, *prev = 0;
    rpush(&head, 1); rpush(&prev, 1);
    while (BUILDS[i].typ != B_END) {
        BNode b = BUILDS[i];
        if (b.typ == B_EVAR || b.typ == B_CALL) {
            T *seg, *end;
            if (b.typ == B_EVAR) { seg = bs[b.bind]; end = be[b.bind]; }
            else { seg = call_fn(b.name, blist(b.sub, bs, be, 0)); end = 0; }
            if (!seg) { i++; continue; }
            if (end == 0 && tail == 0 && BUILDS[i + 1].typ == B_END) {
                /* хвостовой срез/вызов последним элементом — шарим */
                if (prev) prev->sib = seg; else head = seg;
                rpop(2);
                return head;
            }
            T *last = 0;
            for (T *x = seg; x != end; x = x->sib) {
                T *c = clone1(x);
                if (last) last->sib = c; else if (prev) prev->sib = c; else head = c;
                last = c;
            }
            if (last) prev = last;
        } else {
            T *t;
            if (b.typ == B_CONST || b.typ == B_SVAR) {
                T *x = bnode(i, bs, be);
                t = clone1(x);   /* свежая оболочка, sub общий */
            } else {
                t = bnode(i, bs, be);
            }
            if (prev) prev->sib = t; else head = t;
            prev = t;
        }
        i++;
    }
    if (prev) prev->sib = tail; else head = tail;
    rpop(2);
    return head;
}

/* ---------- компактификация (корни + forward-указатели) ---------- */
static T *copy_chain(T *t);
static T *copy_node(T *t) {
    if (!t) return 0;
    if (t->fwd) return t->fwd;
    T *n = clone1(t);
    t->fwd = n;
    n->sub = copy_chain(t->sub);
    return n;
}
static T *copy_chain(T *t) {
    T *head = 0, *prev = 0;
    for (; t; t = t->sib) {
        T *n = copy_node(t);
        if (prev) prev->sib = n; else head = n;
        prev = n;
    }
    return head;
}
static T *gc(T *keep) {
    T *old = arena;
    /* геометрический рост: gc редок на крупных прогонах; если памяти нет —
       обычная компактификация в арену прежнего размера */
    size_t new_n = arena_n << 1;
    if (new_n < arena_n || new_n > ((size_t)1 << 26)) new_n = arena_n;
    T *na = calloc(new_n, sizeof(T));
    if (!na) { new_n = arena_n; na = calloc(new_n, sizeof(T)); }
    if (!na) { fprintf(stderr, "gc: out of memory\n"); exit(2); }
    arena = na; arena_n = new_n; arena_i = 0;
    T *res = copy_chain(keep);
    for (int r = 0; r < rt; r++)
        for (int j = 0; j < RS[r].n; j++) {
            T *v = RS[r].p[j];
            if (v && v != UNBOUND) RS[r].p[j] = copy_chain(v);
        }
    build_consts();                 /* константы живут в текущей арене */
    free(old);
    return res;
}

/* ---------- XML-парсер/сериализатор (кодировка стенда) ---------- */
static T *parse_elem(const char **pp);

static void skip_junk(const char **pp) {
    const char *s = *pp;
    for (;;) {
        while (*s == ' ' || *s == '\n' || *s == '\r' || *s == '\t') s++;
        if (s[0] == '<' && s[1] == '!' && s[2] == '-') {
            s = strstr(s + 3, "-->");
            if (!s) { fprintf(stderr, "XML: незакрытый комментарий\n"); exit(1); }
            s += 3;
        } else if (s[0] == '<' && (s[1] == '?' || s[1] == '!')) {
            s = strchr(s, '>');
            if (!s) { fprintf(stderr, "XML: служебная конструкция\n"); exit(1); }
            s += 1;
        } else break;
    }
    *pp = s;
}

static T *chain_rev(T *head) { /* не используется; оставлено для ясности */ (void)head; return 0; }

static void chain_add(T ***pp, T *t) { **pp = t; *pp = &t->sib; }

static T *parse_elem(const char **pp) {
    skip_junk(pp);
    const char *s = *pp;
    if (*s != '<') { fprintf(stderr, "XML: ожидался <\n"); exit(1); }
    s++;
    const char *nb = s;
    while (*s && *s != ' ' && *s != '>' && *s != '/' && *s != '\n' && *s != '\r' && *s != '\t') s++;
    const char *tag = intern(nb, (size_t)(s - nb));

    T *marker = mk('b', 0, mk('s', tag, 0));
    T *head = mk('b', 0, marker);          /* элемент = ((Tag атрибуты… )контент…) */
    T **tailp = &marker->sib;              /* контент — сиблинги маркера */
    T **atp = &marker->sub->sib;           /* атрибуты — ВНУТРИ маркера (формат 2001) */

    /* атрибуты */
    for (;;) {
        skip_junk(&s);
        if (*s == '>' || *s == '/') break;
        const char *ab = s;
        while (*s && *s != '=' && *s != ' ' && *s != '>') s++;
        const char *aname = intern(ab, (size_t)(s - ab));
        skip_junk(&s);
        if (*s == '=') {
            s++;
            skip_junk(&s);
            if (*s == '"') {
                s++;
                const char *vb = s;
                while (*s && *s != '"') s++;
                T *attr = mk('b', 0, mk('s', aname, 0));
                attr->sub->sib = mk('s', intern(vb, (size_t)(s - vb)), 0);
                chain_add(&atp, attr);
                s++;
            }
        }
    }
    if (*s == '/') {
        s += 2;             /* <Tag .../> */
        *pp = s;
        return head;
    }
    s++;                    /* > */
    /* содержимое: текст -> атомы, вложенные элементы */
    for (;;) {
        skip_junk(&s);
        if (*s == '<') {
            if (s[1] == '/') {
                s += 2;
                while (*s && *s != '>') s++;
                s++;
                break;
            }
            T *child = parse_elem(&s);
            chain_add(&tailp, child);
        } else if (*s) {
            const char *b = s;
            while (*s && *s != '<' && *s != ' ' && *s != '\n' && *s != '\r' && *s != '\t') s++;
            if (s > b) chain_add(&tailp, mk('s', intern(b, (size_t)(s - b)), 0));
        } else {
            fprintf(stderr, "XML: неожиданный конец\n"); exit(1);
        }
    }
    *pp = s;
    return head;
}

/* ---------- терм-парсер (вход --input term: AST как термы) ---------- */
static void tskip(const char **pp) {
    while (**pp == ' ' || **pp == '\t' || **pp == '\n' || **pp == '\r') (*pp)++;
}
static T *parse_terms(const char **pp);
static T *parse_term1(const char **pp) {
    tskip(pp);
    if (**pp == '(') {
        (*pp)++;
        T *sub = parse_terms(pp);
        tskip(pp);
        if (**pp == ')') (*pp)++;
        return mk('b', 0, sub);
    }
    if (**pp == '\'') {
        (*pp)++;
        const char *s = *pp;
        while (**pp && **pp != '\'') (*pp)++;
        T *t = mk('s', intern(s, (size_t)(*pp - s)), 0);
        if (**pp == '\'') (*pp)++;
        return t;
    }
    if (**pp == '#') {
        (*pp)++;
        char *end;
        double v = strtod(*pp, &end);
        *pp = end;
        return mknum(v);
    }
    const char *s = *pp;
    while (**pp && ((**pp >= 'a' && **pp <= 'z') || (**pp >= 'A' && **pp <= 'Z') ||
                    (**pp >= '0' && **pp <= '9') || **pp == '_' || **pp == '.')) (*pp)++;
    return mk('s', intern(s, (size_t)(*pp - s)), 0);
}
static T *parse_terms(const char **pp) {
    T *head = 0, *prev = 0;
    for (;;) {
        tskip(pp);
        if (!**pp || **pp == ')') break;
        T *t = parse_term1(pp);
        if (prev) prev->sib = t; else head = t;
        prev = t;
    }
    return head;
}

static int is_elem(T *t) {
    return t && t->kind == 'b' && t->sub && t->sub->kind == 'b' &&
           t->sub->sub && t->sub->sub->kind == 's' && !t->sub->sub->sub;
}

static void ser_term(T *t) {
    if (t->kind == 's') { fputs(t->name, stdout); return; }
    if (t->kind == 'n') { fputs(js_num(t->num), stdout); return; }
    if (is_elem(t)) {
        T *marker = t->sub;
        printf("<%s", marker->sub->name);
        for (T *a = marker->sub->sib; a; a = a->sib)   /* атрибуты (X v) */
            printf(" %s=\"%s\"", a->sub->name,
                   a->sub->sib ? a->sub->sib->name : "");
        if (!marker->sib) { printf("/>"); return; }
        printf(">");
        for (T *c = marker->sib; c; c = c->sib) ser_term(c);
        printf("</%s>", marker->sub->name);
        return;
    }
    fprintf(stderr, "сериализация: неизвестный терм\n"); exit(2);
}

static void dump_chain(T *t, int ind);

static void dump_term(T *t, int ind) {
    for (int k = 0; k < ind; k++) fputc(' ', stderr);
    if (t->kind == 's') { fprintf(stderr, "SYM %s\n", t->name); return; }
    if (t->kind == 'n') { fprintf(stderr, "NUM %s\n", js_num(t->num)); return; }
    fprintf(stderr, "BRACKET\n");
    dump_chain(t->sub, ind + 2);
}

static void dump_chain(T *t, int ind) {
    for (; t; t = t->sib) dump_term(t, ind);
}

/* ---------- функции остатка ---------- */
static T *fn_Go(T *a);
enum {
    FN_Go = 0
};
static T *run_fn(int f, T *a) {
  for (;;) {
    switch (f) {
    case FN_Go: { /* Go */
      for (;;) {
    {
      T *bs[1] = {0}, *be[1];
      for (int j = 0; j < 1; j++) be[j] = UNBOUND;
      rpush(&a, 1); rpush(bs, 1); rpush(be, 1);
      { T *v0 = a;
        if (!v0 || v0->kind != 'b') goto Lf0;
        { T *v1 = v0->sub;
          if (!v1 || v1->kind != 's' || v1->name != PATS[2].name) goto Lf0;
          v1 = v1->sib;
          if (v1) goto Lf0;
          if (v1) goto Lf0;
        }
        v0 = v0->sib;
        if (v0) goto Lf0;
        { T *h = 0, *p = 0;
          rpush(&h, 1); rpush(&p, 1);
        { T *ha1 = 0, *pa1 = 0;
          rpush(&ha1, 1); rpush(&pa1, 1);
          { T *ha2 = 0, *pa2 = 0;
            rpush(&ha2, 1); rpush(&pa2, 1);
            { T *x = CONSTS[0], *t = clone1(x);
              if (pa2) pa2->sib = t; else ha2 = t; pa2 = t; }
            rpop(2);
            { T *seg = bi_Fn2s(ha2), *end = 0, *last = 0;
              for (T *x = seg; x != end; x = x->sib) {
                T *c = clone1(x);
                if (last) last->sib = c; else if (pa1) pa1->sib = c; else ha1 = c;
                last = c; }
              if (last) pa1 = last; }
          }
          { T *ha2 = 0, *pa2 = 0;
            rpush(&ha2, 1); rpush(&pa2, 1);
            rpop(2);
            T *seg = bi_Fnl(ha2), *end = 0;
            if (seg) { if (pa1) pa1->sib = seg; else ha1 = seg; }
          }
          rpop(2);
          { T *seg = bi_Fcat(ha1), *end = 0, *last = 0;
            for (T *x = seg; x != end; x = x->sib) {
              T *c = clone1(x);
              if (last) last->sib = c; else if (p) p->sib = c; else h = c;
              last = c; }
            if (last) p = last; }
        }
        { T *ha1 = 0, *pa1 = 0;
          rpush(&ha1, 1); rpush(&pa1, 1);
          { T *ha2 = 0, *pa2 = 0;
            rpush(&ha2, 1); rpush(&pa2, 1);
            { T *ha3 = 0, *pa3 = 0;
              rpush(&ha3, 1); rpush(&pa3, 1);
              { T *x = CONSTS[1], *t = clone1(x);
                if (pa3) pa3->sib = t; else ha3 = t; pa3 = t; }
              { T *ha4 = 0, *pa4 = 0;
                rpush(&ha4, 1); rpush(&pa4, 1);
                { T *x = CONSTS[2], *t = clone1(x);
                  if (pa4) pa4->sib = t; else ha4 = t; pa4 = t; }
                { T *x = CONSTS[3], *t = clone1(x);
                  if (pa4) pa4->sib = t; else ha4 = t; pa4 = t; }
                rpop(2);
                T *seg = bi_Fdiv(ha4), *end = 0;
                if (seg) { if (pa3) pa3->sib = seg; else ha3 = seg; }
              }
              rpop(2);
              T *seg = bi_Fpow(ha3), *end = 0;
              if (seg) { if (pa2) pa2->sib = seg; else ha2 = seg; }
            }
            rpop(2);
            { T *seg = bi_Fn2s(ha2), *end = 0, *last = 0;
              for (T *x = seg; x != end; x = x->sib) {
                T *c = clone1(x);
                if (last) last->sib = c; else if (pa1) pa1->sib = c; else ha1 = c;
                last = c; }
              if (last) pa1 = last; }
          }
          { T *ha2 = 0, *pa2 = 0;
            rpush(&ha2, 1); rpush(&pa2, 1);
            rpop(2);
            T *seg = bi_Fnl(ha2), *end = 0;
            if (seg) { if (pa1) pa1->sib = seg; else ha1 = seg; }
          }
          rpop(2);
          { T *seg = bi_Fcat(ha1), *end = 0, *last = 0;
            for (T *x = seg; x != end; x = x->sib) {
              T *c = clone1(x);
              if (last) last->sib = c; else if (p) p->sib = c; else h = c;
              last = c; }
            if (last) p = last; }
        }
        { T *ha1 = 0, *pa1 = 0;
          rpush(&ha1, 1); rpush(&pa1, 1);
          { T *ha2 = 0, *pa2 = 0;
            rpush(&ha2, 1); rpush(&pa2, 1);
            { T *ha3 = 0, *pa3 = 0;
              rpush(&ha3, 1); rpush(&pa3, 1);
              { T *x = CONSTS[4], *t = clone1(x);
                if (pa3) pa3->sib = t; else ha3 = t; pa3 = t; }
              { T *ha4 = 0, *pa4 = 0;
                rpush(&ha4, 1); rpush(&pa4, 1);
                { T *x = CONSTS[5], *t = clone1(x);
                  if (pa4) pa4->sib = t; else ha4 = t; pa4 = t; }
                { T *x = CONSTS[6], *t = clone1(x);
                  if (pa4) pa4->sib = t; else ha4 = t; pa4 = t; }
                rpop(2);
                T *seg = bi_Fdiv(ha4), *end = 0;
                if (seg) { if (pa3) pa3->sib = seg; else ha3 = seg; }
              }
              rpop(2);
              T *seg = bi_Fpow(ha3), *end = 0;
              if (seg) { if (pa2) pa2->sib = seg; else ha2 = seg; }
            }
            rpop(2);
            { T *seg = bi_Fn2s(ha2), *end = 0, *last = 0;
              for (T *x = seg; x != end; x = x->sib) {
                T *c = clone1(x);
                if (last) last->sib = c; else if (pa1) pa1->sib = c; else ha1 = c;
                last = c; }
              if (last) pa1 = last; }
          }
          { T *ha2 = 0, *pa2 = 0;
            rpush(&ha2, 1); rpush(&pa2, 1);
            rpop(2);
            T *seg = bi_Fnl(ha2), *end = 0;
            if (seg) { if (pa1) pa1->sib = seg; else ha1 = seg; }
          }
          rpop(2);
          { T *seg = bi_Fcat(ha1), *end = 0, *last = 0;
            for (T *x = seg; x != end; x = x->sib) {
              T *c = clone1(x);
              if (last) last->sib = c; else if (p) p->sib = c; else h = c;
              last = c; }
            if (last) p = last; }
        }
        { T *ha1 = 0, *pa1 = 0;
          rpush(&ha1, 1); rpush(&pa1, 1);
          { T *ha2 = 0, *pa2 = 0;
            rpush(&ha2, 1); rpush(&pa2, 1);
            { T *ha3 = 0, *pa3 = 0;
              rpush(&ha3, 1); rpush(&pa3, 1);
              { T *x = CONSTS[7], *t = clone1(x);
                if (pa3) pa3->sib = t; else ha3 = t; pa3 = t; }
              { T *x = CONSTS[8], *t = clone1(x);
                if (pa3) pa3->sib = t; else ha3 = t; pa3 = t; }
              rpop(2);
              T *seg = bi_Fpow(ha3), *end = 0;
              if (seg) { if (pa2) pa2->sib = seg; else ha2 = seg; }
            }
            rpop(2);
            { T *seg = bi_Fn2s(ha2), *end = 0, *last = 0;
              for (T *x = seg; x != end; x = x->sib) {
                T *c = clone1(x);
                if (last) last->sib = c; else if (pa1) pa1->sib = c; else ha1 = c;
                last = c; }
              if (last) pa1 = last; }
          }
          { T *ha2 = 0, *pa2 = 0;
            rpush(&ha2, 1); rpush(&pa2, 1);
            rpop(2);
            T *seg = bi_Fnl(ha2), *end = 0;
            if (seg) { if (pa1) pa1->sib = seg; else ha1 = seg; }
          }
          rpop(2);
          { T *seg = bi_Fcat(ha1), *end = 0, *last = 0;
            for (T *x = seg; x != end; x = x->sib) {
              T *c = clone1(x);
              if (last) last->sib = c; else if (p) p->sib = c; else h = c;
              last = c; }
            if (last) p = last; }
        }
        { T *ha1 = 0, *pa1 = 0;
          rpush(&ha1, 1); rpush(&pa1, 1);
          { T *ha2 = 0, *pa2 = 0;
            rpush(&ha2, 1); rpush(&pa2, 1);
            { T *ha3 = 0, *pa3 = 0;
              rpush(&ha3, 1); rpush(&pa3, 1);
              { T *x = CONSTS[9], *t = clone1(x);
                if (pa3) pa3->sib = t; else ha3 = t; pa3 = t; }
              { T *x = CONSTS[10], *t = clone1(x);
                if (pa3) pa3->sib = t; else ha3 = t; pa3 = t; }
              rpop(2);
              T *seg = bi_Fdiv(ha3), *end = 0;
              if (seg) { if (pa2) pa2->sib = seg; else ha2 = seg; }
            }
            rpop(2);
            { T *seg = bi_Fn2s(ha2), *end = 0, *last = 0;
              for (T *x = seg; x != end; x = x->sib) {
                T *c = clone1(x);
                if (last) last->sib = c; else if (pa1) pa1->sib = c; else ha1 = c;
                last = c; }
              if (last) pa1 = last; }
          }
          { T *ha2 = 0, *pa2 = 0;
            rpush(&ha2, 1); rpush(&pa2, 1);
            rpop(2);
            T *seg = bi_Fnl(ha2), *end = 0;
            if (seg) { if (pa1) pa1->sib = seg; else ha1 = seg; }
          }
          rpop(2);
          { T *seg = bi_Fcat(ha1), *end = 0, *last = 0;
            for (T *x = seg; x != end; x = x->sib) {
              T *c = clone1(x);
              if (last) last->sib = c; else if (p) p->sib = c; else h = c;
              last = c; }
            if (last) p = last; }
        }
        { T *ha1 = 0, *pa1 = 0;
          rpush(&ha1, 1); rpush(&pa1, 1);
          { T *ha2 = 0, *pa2 = 0;
            rpush(&ha2, 1); rpush(&pa2, 1);
            { T *ha3 = 0, *pa3 = 0;
              rpush(&ha3, 1); rpush(&pa3, 1);
              { T *x = CONSTS[11], *t = clone1(x);
                if (pa3) pa3->sib = t; else ha3 = t; pa3 = t; }
              { T *x = CONSTS[12], *t = clone1(x);
                if (pa3) pa3->sib = t; else ha3 = t; pa3 = t; }
              rpop(2);
              T *seg = bi_Fpow(ha3), *end = 0;
              if (seg) { if (pa2) pa2->sib = seg; else ha2 = seg; }
            }
            rpop(2);
            { T *seg = bi_Fn2s(ha2), *end = 0, *last = 0;
              for (T *x = seg; x != end; x = x->sib) {
                T *c = clone1(x);
                if (last) last->sib = c; else if (pa1) pa1->sib = c; else ha1 = c;
                last = c; }
              if (last) pa1 = last; }
          }
          { T *ha2 = 0, *pa2 = 0;
            rpush(&ha2, 1); rpush(&pa2, 1);
            rpop(2);
            T *seg = bi_Fnl(ha2), *end = 0;
            if (seg) { if (pa1) pa1->sib = seg; else ha1 = seg; }
          }
          rpop(2);
          { T *seg = bi_Fcat(ha1), *end = 0, *last = 0;
            for (T *x = seg; x != end; x = x->sib) {
              T *c = clone1(x);
              if (last) last->sib = c; else if (p) p->sib = c; else h = c;
              last = c; }
            if (last) p = last; }
        }
        { T *ha1 = 0, *pa1 = 0;
          rpush(&ha1, 1); rpush(&pa1, 1);
          { T *ha2 = 0, *pa2 = 0;
            rpush(&ha2, 1); rpush(&pa2, 1);
            { T *ha3 = 0, *pa3 = 0;
              rpush(&ha3, 1); rpush(&pa3, 1);
              { T *x = CONSTS[13], *t = clone1(x);
                if (pa3) pa3->sib = t; else ha3 = t; pa3 = t; }
              { T *x = CONSTS[14], *t = clone1(x);
                if (pa3) pa3->sib = t; else ha3 = t; pa3 = t; }
              rpop(2);
              T *seg = bi_Fsub(ha3), *end = 0;
              if (seg) { if (pa2) pa2->sib = seg; else ha2 = seg; }
            }
            rpop(2);
            { T *seg = bi_Fn2s(ha2), *end = 0, *last = 0;
              for (T *x = seg; x != end; x = x->sib) {
                T *c = clone1(x);
                if (last) last->sib = c; else if (pa1) pa1->sib = c; else ha1 = c;
                last = c; }
              if (last) pa1 = last; }
          }
          { T *ha2 = 0, *pa2 = 0;
            rpush(&ha2, 1); rpush(&pa2, 1);
            rpop(2);
            T *seg = bi_Fnl(ha2), *end = 0;
            if (seg) { if (pa1) pa1->sib = seg; else ha1 = seg; }
          }
          rpop(2);
          { T *seg = bi_Fcat(ha1), *end = 0, *last = 0;
            for (T *x = seg; x != end; x = x->sib) {
              T *c = clone1(x);
              if (last) last->sib = c; else if (p) p->sib = c; else h = c;
              last = c; }
            if (last) p = last; }
        }
        { T *ha1 = 0, *pa1 = 0;
          rpush(&ha1, 1); rpush(&pa1, 1);
          { T *ha2 = 0, *pa2 = 0;
            rpush(&ha2, 1); rpush(&pa2, 1);
            { T *ha3 = 0, *pa3 = 0;
              rpush(&ha3, 1); rpush(&pa3, 1);
              { T *x = CONSTS[15], *t = clone1(x);
                if (pa3) pa3->sib = t; else ha3 = t; pa3 = t; }
              { T *x = CONSTS[16], *t = clone1(x);
                if (pa3) pa3->sib = t; else ha3 = t; pa3 = t; }
              rpop(2);
              T *seg = bi_Fadd(ha3), *end = 0;
              if (seg) { if (pa2) pa2->sib = seg; else ha2 = seg; }
            }
            rpop(2);
            { T *seg = bi_Fn2s(ha2), *end = 0, *last = 0;
              for (T *x = seg; x != end; x = x->sib) {
                T *c = clone1(x);
                if (last) last->sib = c; else if (pa1) pa1->sib = c; else ha1 = c;
                last = c; }
              if (last) pa1 = last; }
          }
          { T *ha2 = 0, *pa2 = 0;
            rpush(&ha2, 1); rpush(&pa2, 1);
            rpop(2);
            T *seg = bi_Fnl(ha2), *end = 0;
            if (seg) { if (pa1) pa1->sib = seg; else ha1 = seg; }
          }
          rpop(2);
          { T *seg = bi_Fcat(ha1), *end = 0, *last = 0;
            for (T *x = seg; x != end; x = x->sib) {
              T *c = clone1(x);
              if (last) last->sib = c; else if (p) p->sib = c; else h = c;
              last = c; }
            if (last) p = last; }
        }
        { T *ha1 = 0, *pa1 = 0;
          rpush(&ha1, 1); rpush(&pa1, 1);
          { T *ha2 = 0, *pa2 = 0;
            rpush(&ha2, 1); rpush(&pa2, 1);
            { T *ha3 = 0, *pa3 = 0;
              rpush(&ha3, 1); rpush(&pa3, 1);
              rpop(2);
              T *seg = bi_Fnan(ha3), *end = 0;
              if (seg) { if (pa2) pa2->sib = seg; else ha2 = seg; }
            }
            rpop(2);
            { T *seg = bi_Fn2s(ha2), *end = 0, *last = 0;
              for (T *x = seg; x != end; x = x->sib) {
                T *c = clone1(x);
                if (last) last->sib = c; else if (pa1) pa1->sib = c; else ha1 = c;
                last = c; }
              if (last) pa1 = last; }
          }
          { T *ha2 = 0, *pa2 = 0;
            rpush(&ha2, 1); rpush(&pa2, 1);
            rpop(2);
            T *seg = bi_Fnl(ha2), *end = 0;
            if (seg) { if (pa1) pa1->sib = seg; else ha1 = seg; }
          }
          rpop(2);
          { T *seg = bi_Fcat(ha1), *end = 0, *last = 0;
            for (T *x = seg; x != end; x = x->sib) {
              T *c = clone1(x);
              if (last) last->sib = c; else if (p) p->sib = c; else h = c;
              last = c; }
            if (last) p = last; }
        }
        { T *ha1 = 0, *pa1 = 0;
          rpush(&ha1, 1); rpush(&pa1, 1);
          { T *ha2 = 0, *pa2 = 0;
            rpush(&ha2, 1); rpush(&pa2, 1);
            { T *x = CONSTS[17], *t = clone1(x);
              if (pa2) pa2->sib = t; else ha2 = t; pa2 = t; }
            rpop(2);
            { T *seg = bi_Fn2s(ha2), *end = 0, *last = 0;
              for (T *x = seg; x != end; x = x->sib) {
                T *c = clone1(x);
                if (last) last->sib = c; else if (pa1) pa1->sib = c; else ha1 = c;
                last = c; }
              if (last) pa1 = last; }
          }
          { T *ha2 = 0, *pa2 = 0;
            rpush(&ha2, 1); rpush(&pa2, 1);
            rpop(2);
            T *seg = bi_Fnl(ha2), *end = 0;
            if (seg) { if (pa1) pa1->sib = seg; else ha1 = seg; }
          }
          rpop(2);
          { T *seg = bi_Fcat(ha1), *end = 0, *last = 0;
            for (T *x = seg; x != end; x = x->sib) {
              T *c = clone1(x);
              if (last) last->sib = c; else if (p) p->sib = c; else h = c;
              last = c; }
            if (last) p = last; }
        }
        { T *ha1 = 0, *pa1 = 0;
          rpush(&ha1, 1); rpush(&pa1, 1);
          { T *ha2 = 0, *pa2 = 0;
            rpush(&ha2, 1); rpush(&pa2, 1);
            { T *ha3 = 0, *pa3 = 0;
              rpush(&ha3, 1); rpush(&pa3, 1);
              { T *x = CONSTS[18], *t = clone1(x);
                if (pa3) pa3->sib = t; else ha3 = t; pa3 = t; }
              { T *ha4 = 0, *pa4 = 0;
                rpush(&ha4, 1); rpush(&pa4, 1);
                { T *x = CONSTS[19], *t = clone1(x);
                  if (pa4) pa4->sib = t; else ha4 = t; pa4 = t; }
                { T *x = CONSTS[20], *t = clone1(x);
                  if (pa4) pa4->sib = t; else ha4 = t; pa4 = t; }
                rpop(2);
                T *seg = bi_Fadd(ha4), *end = 0;
                if (seg) { if (pa3) pa3->sib = seg; else ha3 = seg; }
              }
              rpop(2);
              T *seg = bi_Fmul(ha3), *end = 0;
              if (seg) { if (pa2) pa2->sib = seg; else ha2 = seg; }
            }
            rpop(2);
            { T *seg = bi_Fn2s(ha2), *end = 0, *last = 0;
              for (T *x = seg; x != end; x = x->sib) {
                T *c = clone1(x);
                if (last) last->sib = c; else if (pa1) pa1->sib = c; else ha1 = c;
                last = c; }
              if (last) pa1 = last; }
          }
          { T *ha2 = 0, *pa2 = 0;
            rpush(&ha2, 1); rpush(&pa2, 1);
            rpop(2);
            T *seg = bi_Fnl(ha2), *end = 0;
            if (seg) { if (pa1) pa1->sib = seg; else ha1 = seg; }
          }
          rpop(2);
          T *seg = bi_Fcat(ha1), *end = 0;
          if (seg) { if (p) p->sib = seg; else h = seg; }
        }
          rpop(2);
          rpop(3);
          return h;
        }
        Lf0: ;
      }
      rpop(3);
    }
    fprintf(stderr, "Go: ни один слог не подошёл\n"); exit(3);
      }
    }
    default: fprintf(stderr, "run_fn: bad id %%d\n", f); exit(2);
    }
  }
}
static T *fn_Go(T *a) { return run_fn(FN_Go, a); }
static T *call_fn(const char *fname, T *args) {
    if (fname[0] == 'F') {
        if (!strcmp(fname, "Fadd")) return bi_Fadd(args);
        if (!strcmp(fname, "Fsub")) return bi_Fsub(args);
        if (!strcmp(fname, "Fmul")) return bi_Fmul(args);
        if (!strcmp(fname, "Fdiv")) return bi_Fdiv(args);
        if (!strcmp(fname, "Fpow")) return bi_Fpow(args);
        if (!strcmp(fname, "Fmod")) return bi_Fmod(args);
        if (!strcmp(fname, "Fnan")) return bi_Fnan(args);
        if (!strcmp(fname, "Fn2s")) return bi_Fn2s(args);
        if (!strcmp(fname, "Fnl")) return bi_Fnl(args);
        if (!strcmp(fname, "Fcat")) return bi_Fcat(args);
    }
    if (!strcmp(fname, "Go")) return fn_Go(args);
    fprintf(stderr, "нет функции %s\n", fname); exit(2);
}

/* ---------- main ---------- */
static int run_main(int argc, char **argv);
struct MARGS { int argc; char **argv; int rc; };
static void *mworker(void *p) {
    struct MARGS *q = (struct MARGS *)p;
    q->rc = run_main(q->argc, q->argv);
    return 0;
}

int main(int argc, char **argv) {
    /* остаток двойной интерпретации рекурсится на O(шагов) — считаем в
       потоке с большим стеком (виртуально 6 ГБ, физически — по касанию) */
    pthread_attr_t at; pthread_t th;
    pthread_attr_init(&at);
    struct MARGS a = { argc, argv, 0 };
    size_t s_sz = (size_t)6 << 30;
    int pr;
    for (;;) {
        pthread_attr_setstacksize(&at, s_sz);
        pr = pthread_create(&th, &at, mworker, &a);
        if (pr == 0 || s_sz <= (size_t)32 << 20) break;
        s_sz >>= 1;
    }
    if (pr != 0)
        return run_main(argc, argv);
    pthread_join(th, 0);
    return a.rc;
}

static int run_main(int argc, char **argv) {
    if (argc < 2) { fprintf(stderr, "usage: %s input.xml [--bench [reps]]\n", argv[0]); return 1; }
    FILE *f = fopen(argv[1], "rb");
    if (!f) { perror(argv[1]); return 1; }
    fseek(f, 0, SEEK_END); long flen = ftell(f); fseek(f, 0, SEEK_SET);
    char *fbuf = malloc((size_t)flen + 1);
    if (fread(fbuf, 1, (size_t)flen, f) != (size_t)flen) return 1;
    fbuf[flen] = 0; fclose(f);

    POOL = malloc(1 << 20); pool_i = 0;
    /* интернируем имена таблиц — дальше сравнения указателей */
    for (size_t i = 0; i < sizeof PATS / sizeof PATS[0]; i++)
        if (PATS[i].name) PATS[i].name = intern(PATS[i].name, strlen(PATS[i].name));
    for (size_t i = 0; i < sizeof BUILDS / sizeof BUILDS[0]; i++)
        if (BUILDS[i].name) BUILDS[i].name = intern(BUILDS[i].name, strlen(BUILDS[i].name));
    arena_n = 1 << 22;                       /* живое сжимает gc в хвостовых точках */
    arena = calloc(arena_n, sizeof(T));
    build_consts();

    int reps = 1;
    if (argc >= 3 && !strcmp(argv[2], "--bench")) reps = argc >= 4 ? atoi(argv[3]) : 200;

    double sum = 0, best = 1e30;
    for (int r = 0; r < reps; r++) {
        struct timespec t0, t1;
        clock_gettime(CLOCK_MONOTONIC, &t0);
        arena_i = 0; build_consts();   /* тёплый повтор: страницы арены не рефолтятся */

        const char *p = fbuf;
        T *root = parse_terms(&p);
        T *args = root;
        if (getenv("REFAL2C_DEBUG")) {
            fprintf(stderr, "--- root ---\n"); dump_term(root, 0);
            fprintf(stderr, "--- аргументы входа ---\n"); dump_chain(args, 0);
        }
        T *res = fn_Go(args);

        clock_gettime(CLOCK_MONOTONIC, &t1);
        double dt = (t1.tv_sec - t0.tv_sec) + (t1.tv_nsec - t0.tv_nsec) / 1e9;
        sum += dt; if (dt < best) best = dt;
        if (r == 0 && reps == 1) { for (T *t = res; t; t = t->sib) ser_term(t); }
    }
    if (reps > 1)
        fprintf(stderr, "median~%.1f us  best %.1f us  (n=%d reps)\n",
                sum / reps * 1e6, best * 1e6, reps);
    return 0;
}
