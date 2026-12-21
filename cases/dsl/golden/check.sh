#!/bin/bash
# check.sh — сверка архивированных golden DSL (cases/dsl/golden) с двумя
# оракулами: настоящим Langium arithmetics CLI (example*.calc из корпуса
# Langium + локальные .calc рядом) и зеркалом calc_parse.py.
# Входы берутся ИЗ РЕПОЗИТОРИЯ (golden/*.calc), ничего из /tmp не нужно.
# Ожидаемые exit — EXITS.txt ("exit NAME = N", по умолчанию 0).
# Окружение: LANGIUM_ARITH (default /home/user/langium/examples/arithmetics),
#            NODE (default: node из PATH; нужен >= 21 — langium-cli).
set -u
G=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
DSL=$(dirname "$G")
A=${LANGIUM_ARITH:-/home/user/langium/examples/arithmetics}
NODE=${NODE:-node}
ok=0; bad=0
for f in "$G"/*.calc; do
  base=$(basename "$f" .calc)
  ge=$(sed -n "s/^exit $base = //p" "$G/EXITS.txt"); ge=${ge:-0}
  tmp=$(mktemp -d)
  "$NODE" "$A/bin/cli.js" eval "$f" >"$tmp/g.out" 2>"$tmp/g.err"; arc=$?
  python3 "$DSL/calc_parse.py" "$f" >"$tmp/o.out" 2>"$tmp/o.err"; orc=$?
  if [ "$arc" = "$ge" ] && [ "$orc" = "$ge" ] \
     && cmp -s "$tmp/g.out" "$G/$base.golden.out" && cmp -s "$tmp/g.err" "$G/$base.golden.err" \
     && cmp -s "$tmp/o.out" "$G/$base.golden.out" && cmp -s "$tmp/o.err" "$G/$base.golden.err"; then
    echo "GOLDEN-OK $base.calc"; ok=$((ok+1))
  else
    echo "GOLDEN-DIFF $base.calc (exit langium=$arc mirror=$orc expected=$ge)"
    diff "$G/$base.golden.out" "$tmp/g.out" | head -4
    diff "$G/$base.golden.err" "$tmp/g.err" | head -8
    diff "$G/$base.golden.out" "$tmp/o.out" | head -4
    diff "$G/$base.golden.err" "$tmp/o.err" | head -8
    bad=$((bad+1))
  fi
  rm -rf "$tmp"
done
echo "golden-ok=$ok golden-diff=$bad"
[ "$bad" = 0 ]
