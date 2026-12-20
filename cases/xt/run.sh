#!/bin/bash
# run.sh — сборка и смоук-тест стиля: bash run.sh copy
set -u
S="$1"
cd "$(dirname "$0")"
mkdir -p build bin tests/out
python3 sew.py engine "styles/$S.sxl" > "build/$S.engine.ref" || exit 1
python3 sew.py residual "styles/$S.sxl" > "build/$S.residual.ref" || exit 1
for V in engine residual test; do
  if [ "$V" = test ]; then cat engine_core.ref "tests/$S.test.ref" > "build/$S.test.ref"; fi
  python3 ../refal2c/refal2c.py "build/$S.$V.ref" --entry Go --style doc > "build/$S.$V.c" || { echo "T-FAIL $S/$V (trans)"; exit 1; }
  gcc -O2 -o "bin/$S.$V" "build/$S.$V.c" -lpthread -lm || { echo "T-FAIL $S/$V (cc)"; exit 1; }
  "./bin/$S.$V" "inputs/${S}_8.xml" > "tests/out/$S.$V.txt" 2>/dev/null
  echo "exit=$? $S/$V: $(cat tests/out/$S.$V.txt | head -c 200)"
done
if cmp -s "tests/out/$S.engine.txt" "tests/out/$S.residual.txt" && cmp -s "tests/out/$S.engine.txt" "tests/out/$S.test.txt"; then
  echo "MATCH $S"
else
  echo "DIFF $S"
  head -c 400 "tests/out/$S.engine.txt"; echo; head -c 400 "tests/out/$S.residual.txt"; echo; head -c 400 "tests/out/$S.test.txt"
fi
