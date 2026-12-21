#!/bin/bash
# sew_run.sh — обёртка сьюта для ШИТОГО остатка (sew_lox.py): .lox -> остаток -> прогон
# Пути — относительно этого скрипта (golden-tests/cases/lox или bench/lox).
d=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
R2CDIR=""
for cand in "$d/../../bench/refal2c" "$d/../refal2c"; do
  if [ -f "$cand/refal2c.py" ]; then R2CDIR="$cand"; break; fi
done
if [ -z "$R2CDIR" ]; then echo "sew_run.sh: refal2c.py not found" >&2; exit 3; fi
b="$d/build/sewcache"
mkdir -p "$b"
key=$(echo "$1" | md5sum | cut -c1-16)
if [ ! -f "$b/$key.bin" ] || [ "$1" -nt "$b/$key.bin" ]; then
  python3 "$d/sew_lox.py" "$1" > "$b/$key.ref" 2>"$b/$key.serr"
  rc=$?
  if [ $rc -ne 0 ]; then cat "$b/$key.serr" >&2; exit $rc; fi
  python3 "$R2CDIR/refal2c.py" "$b/$key.ref" --entry Go --input none > "$b/$key.c" 2>"$b/$key.terr"
  rc=$?
  if [ $rc -ne 0 ]; then cat "$b/$key.terr" >&2; exit 3; fi
  python3 "$R2CDIR/split_runfn.py" < "$b/$key.c" > "$b/$key.split.c" 2>>"$b/$key.terr"
  rc=$?
  if [ $rc -ne 0 ]; then cat "$b/$key.terr" >&2; exit 3; fi
  if [ "$(wc -c < "$b/$key.c")" -gt 8000000 ]; then
    # огромный TU: multi-TU сплит (лекарство от OOM cc1), см. split_tu.py
    python3 "$R2CDIR/split_tu.py" "$b/$key.split.c" "$b/$key.tu"
    rc=$?
    if [ $rc -ne 0 ]; then exit 3; fi
    # TMPDIR на диск: /tmp может быть tmpfs (RAM) — cc1 умирает от OOM
    mkdir -p "$b/$key.tmp"
    TMPDIR="$b/$key.tmp" gcc -O0 -o "$b/$key.bin" "$b/$key.tu"/*.c -lpthread -lm 2>"$b/$key.cerr"
  else
    gcc -O0 -o "$b/$key.bin" "$b/$key.split.c" -lpthread -lm 2>"$b/$key.cerr"
  fi
  rc=$?
  if [ $rc -ne 0 ]; then cat "$b/$key.cerr" >&2; exit 3; fi
fi
exec "$b/$key.bin" /dev/null
