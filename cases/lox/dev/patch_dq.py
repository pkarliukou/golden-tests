p = '/home/user/karliukou_double/bench/refal2c/refal2c.py'
lines = open(p).read().splitlines(keepends=True)
# найти ветку одинарных кавычек parse_term1: строка с "if (**pp ==" и "''" - после неё блок до "    }"
i = None
for k, ln in enumerate(lines):
    if 'parse_term1' in ln and 'static T' in ln:
        i = k
        break
assert i is not None
# найти закрытие ветки кавычек: первая строка "    }" после i+3
j = None
for k in range(i + 3, i + 20):
    if lines[k].rstrip() == '    }':
        j = k
        break
assert j is not None, "closing brace not found"
branch = '''    if (**pp == 34) {
        (*pp)++;
        size_t cap = 64, nq = 0;
        char *buf = (char *)malloc(cap);
        while (**pp && **pp != 34) {
            char c = **pp;
            if (c == 92 && (*pp)[1]) {
                (*pp)++;
                char e = **pp;
                c = (e == 110) ? 10 : (e == 116) ? 9 : e;
            }
            if (nq + 1 >= cap) { cap *= 2; buf = (char *)realloc(buf, cap); }
            buf[nq++] = c;
            (*pp)++;
        }
        if (**pp == 34) (*pp)++;
        T *t = mk('s', intern(buf, nq), 0);
        free(buf);
        return t;
    }
'''
lines.insert(j + 1, branch)
open(p, 'w').write(''.join(lines))
print('inserted after line', j + 1)
