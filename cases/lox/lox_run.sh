#!/bin/bash
# lox_run.sh FILE.lox — Кейс 2: модельный интерпретатор Lox на субстрате.
# Парсинг+резолв (lox_py.py --term) → AST-терм → loxeval (lox_eval.ref).
# Компиляционные ошибки — exit 65 (как jlox), runtime — exit 70 (Ferr).
# Пути — относительно этого скрипта (golden-tests/cases/lox или bench/lox);
# бинарь build/loxeval собирается при первом запуске / при изменении исходников.
d=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
R2C=""
for cand in "$d/../../bench/refal2c/refal2c.py" "$d/../refal2c/refal2c.py"; do
  if [ -f "$cand" ]; then R2C="$cand"; break; fi
done
f="$1"
t=$(mktemp /tmp/loxeval.XXXXXX.ast) || exit 1
python3 "$d/lox_py.py" --term "$f" > "$t"
rc=$?
if [ $rc -ne 0 ]; then rm -f "$t"; exit $rc; fi
bin="$d/build/loxeval"
if [ ! -x "$bin" ] || [ "$d/lox_eval.ref" -nt "$bin" ] || { [ -n "$R2C" ] && [ "$R2C" -nt "$bin" ]; }; then
  if [ -z "$R2C" ]; then echo "lox_run.sh: refal2c.py not found" >&2; rm -f "$t"; exit 3; fi
  mkdir -p "$d/build" || { rm -f "$t"; exit 3; }
  python3 "$R2C" "$d/lox_eval.ref" --entry Go --input term > "$bin.c" || { rm -f "$t"; exit 3; }
  gcc -O2 -o "$bin" "$bin.c" -lpthread -lm || { rm -f "$t"; exit 3; }
  rm -f "$bin.c"
fi
"$bin" "$t"
rc=$?
rm -f "$t"
exit $rc
