import io
p = '/home/user/karliukou_double/bench/lox/lox_eval.ref'
src = open(p).read()
bad = '".' + "'" + '"'   # ".'"  ->  кавычка-точка-апостроф-кавычка? нет: точка-апостроф
bad = '".' + "'" + '"'
# в файле текст: s.nm ".'"   т.е. строка ".'"  (quote, dot, apostrophe-quote?)
# точнее по grep: s.nm \".'\"  -> содержимое между кавычек = .'
bad = '"' + "." + "'" + '"'      # ".'"
good = '"' + "'" + "." + '"'     # "'."
cnt = src.count(bad)
src = src.replace(bad, good)
open(p, 'w').write(src)
print('replaced', cnt)
