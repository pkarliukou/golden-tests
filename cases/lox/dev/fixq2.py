import re
src = open('/home/user/karliukou_double/bench/lox/sew_lox.py').read()
i = src.index("def q(s):")
j = src.index("def num(v):")
new_q = (
    "def q(s):\n"
    "    \"\"\"Атом в двойных кавычках с эскейпами (многострочные строки и т.п.).\"\"\"\n"
    "    return '\"' + s.replace(chr(92), chr(92)*2).replace('\"', chr(92) + '\"')\n"
    "                  .replace(chr(10), chr(92) + 'n').replace(chr(9), chr(92) + 't') + '\"'\n\n\n"
)
src = src[:i] + new_q + src[j:]
open('/home/user/karliukou_double/bench/lox/sew_lox.py', 'w').write(src)
print('q() patched')
