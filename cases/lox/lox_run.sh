#!/bin/bash
# lox_run.sh FILE.lox — Кейс 2: модельный интерпретатор Lox на субстрате.
# Парсинг+резолв (lox_py.py --term) → AST-терм → loxeval (lox_eval.ref).
# Компиляционные ошибки — exit 65 (как jlox), runtime — exit 70 (Ferr).
f="$1"
t=$(mktemp /tmp/loxeval.XXXXXX.ast) || exit 1
python3 /home/user/karliukou_double/bench/lox/lox_py.py --term "$f" > "$t"
rc=$?
if [ $rc -ne 0 ]; then rm -f "$t"; exit $rc; fi
/home/user/karliukou_double/bench/lox/build/loxeval "$t"
rc=$?
rm -f "$t"
exit $rc
