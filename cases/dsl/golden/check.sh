A=/home/user/langium/examples/arithmetics
cd /home/user/karliukou_double/bench/dsl
for f in $A/example/example.calc $A/example/recursions.calc /tmp/p/prec.calc /tmp/p/kw.calc /tmp/p/paren.calc /tmp/p/dup.calc /tmp/p/t1_div0.calc /tmp/p/t2_arity.calc /tmp/p/t3_unknown.calc /tmp/p/t4_fwd.calc; do
  base=$(basename $f)
  /home/user/tools/node22/bin/node $A/bin/cli.js eval "$f" >/tmp/p/g.out 2>/tmp/p/g.err; ge=$?
  python3 calc_parse.py "$f" >/tmp/p/o.out 2>/tmp/p/o.err; oe=$?
  if [ "$ge" = "$oe" ] && cmp -s /tmp/p/g.out /tmp/p/o.out && cmp -s /tmp/p/g.err /tmp/p/o.err; then echo "GOLDEN-OK $base"; else echo "GOLDEN-DIFF $base (exit $ge/$oe)"; diff /tmp/p/g.out /tmp/p/o.out | head -4; diff /tmp/p/g.err /tmp/p/o.err | head -8; fi
done
