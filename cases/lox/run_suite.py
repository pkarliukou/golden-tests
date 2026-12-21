#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
run_suite.py — golden-харнесс официального сьюта Lox (Кейс C).

Точный порт tool/bin/test.dart (munificent/craftinginterpreters, MIT-подобный):
протокол ожиданий в комментариях .lox-скриптов:
  // expect: TEXT            — строка stdout (по порядку вывода);
  // Error TEXT              — ошибка компиляции: ожидается «[line N] TEXT»
                               на stderr и exit 65 (EX_DATAERR);
  // [line N] Error TEXT     — то же с явной строкой; можно с тегом языка:
  // [java line N] Error ... — только для сьютов с language == 'java';
  // expect runtime error: M — stderr[0] == M, в трассе есть [line N] с N =
                               строка комментария, exit 70 (EX_SOFTWARE);
  // nontest                 — файл не является тестом.
Бенчмарки (test/benchmark) пропускаются. Каскадные ошибки jlox (panic mode)
— наша модель = jlox, язык сьюта 'java'.

Применение:
  python3 run_suite.py --interp 'java -cp build/java com.craftinginterpreters.lox.Lox' \\
      [--filter prefix] [--root /path/to/craftinginterpreters] [--json out.json]
© Корлюков Павел Николаевич (Pavel Karliukou), 2026.
"""
import argparse
import json
import os
import re
import subprocess
import sys

RE_EXPECT = re.compile(r"// expect: ?(.*)")
RE_ERR = re.compile(r"// (Error.*)")
RE_ERRLINE = re.compile(r"// \[((java|c) )?line (\d+)\] (Error.*)")
RE_RT = re.compile(r"// expect runtime error: (.+)")
RE_SYNTAX = re.compile(r"\[.*line (\d+)\] (Error.+)")
RE_STACK = re.compile(r"\[line (\d+)\]")
RE_NONTEST = re.compile(r"// nontest")

# карта состояний jlox-сьюта (из _defineTestSuites: конкретное поверх общего)
JLOX_TESTS = {
    "test": "pass",
    "test/scanning": "skip",
    "test/expressions": "skip",
    "test/number/nan_equality.lox": "skip",
    "test/limit/loop_too_large.lox": "skip",
    "test/limit/no_reuse_constants.lox": "skip",
    "test/limit/too_many_constants.lox": "skip",
    "test/limit/too_many_locals.lox": "skip",
    "test/limit/too_many_upvalues.lox": "skip",
    "test/limit/stack_overflow.lox": "skip",
}


def suite_state(path, tests):
    """Их Test.parse(): побеждает самая специфичная компонента пути."""
    parts = path.split("/")
    subpath, state = "", None
    for part in parts:
        if subpath:
            subpath += "/"
        subpath += part
        if subpath in tests:
            state = tests[subpath]
    return state


class Test:
    def __init__(self, root, path, lang="java"):
        self.root, self.path, self.lang = root, path, lang
        self.expected_output = []       # (line, text)
        self.expected_errors = set()    # "[N] Msg"
        self.expected_rt = None
        self.rt_line = 0
        self.expected_exit = 0

    def parse(self):
        lines = open(self.path).read().split("\n")
        for line_num, line in enumerate(lines, 1):
            if RE_NONTEST.search(line):
                return False
            m = RE_EXPECT.search(line)
            if m:
                self.expected_output.append((line_num, m.group(1)))
                continue
            m = RE_ERR.search(line)
            if m:
                self.expected_errors.add("[%d] %s" % (line_num, m.group(1)))
                self.expected_exit = 65
                continue
            m = RE_ERRLINE.search(line)
            if m:
                lang, ln, msg = m.group(2), m.group(3), m.group(4)
                if lang is None or lang == self.lang:
                    self.expected_errors.add("[%s] %s" % (ln, msg))
                    self.expected_exit = 65
                continue
            m = RE_RT.search(line)
            if m:
                self.rt_line = line_num
                self.expected_rt = m.group(1)
                self.expected_exit = 70
        if self.expected_errors and self.expected_rt is not None:
            print("TEST ERROR %s: compile+runtime" % self.path)
            return False
        return True

    def run(self, cmd):
        args = cmd + [self.path]
        r = subprocess.run(args, capture_output=True, text=True)
        out_lines = r.stdout.replace("\r\n", "\n").split("\n")
        err_lines = r.stderr.replace("\r\n", "\n").split("\n")
        fails = []
        if self.expected_rt is not None:
            fails += self._val_rt(err_lines)
        else:
            fails += self._val_compile(err_lines)
        fails += self._val_exit(r.returncode, err_lines)
        fails += self._val_output(out_lines)
        return fails

    def _val_rt(self, err):
        fails = []
        if len(err) < 2:
            fails.append("Expected runtime error '%s' and got none." % self.expected_rt)
            return fails
        if err[0] != self.expected_rt:
            fails.append("Expected runtime error '%s' and got:" % self.expected_rt)
            fails.append(err[0])
        match = None
        for line in err[1:]:
            match = RE_STACK.search(line)
            if match:
                break
        if not match:
            fails.append("Expected stack trace and got:")
            fails += err[1:]
        elif int(match.group(1)) != self.rt_line:
            fails.append("Expected runtime error on line %d but was on line %s."
                         % (self.rt_line, match.group(1)))
        return fails

    def _val_compile(self, err):
        fails, found, unexpected = [], set(), 0
        for line in err:
            m = RE_SYNTAX.search(line)
            if m:
                e = "[%s] %s" % (m.group(1), m.group(2))
                if e in self.expected_errors:
                    found.add(e)
                else:
                    if unexpected < 10:
                        fails += ["Unexpected error:", line]
                    unexpected += 1
            elif line != "":
                if unexpected < 10:
                    fails += ["Unexpected output on stderr:", line]
                unexpected += 1
        if unexpected > 10:
            fails.append("(truncated %d more...)" % (unexpected - 10))
        for e in sorted(self.expected_errors - found):
            fails.append("Missing expected error: %s" % e)
        return fails

    def _val_exit(self, code, err):
        if code == self.expected_exit:
            return []
        e = err[:10] + (["(truncated...)"] if len(err) > 10 else [])
        return ["Expected return code %d and got %d. Stderr:" % (self.expected_exit, code)] + e

    def _val_output(self, out):
        fails = []
        if out and out[-1] == "":
            out = out[:-1]
        i = 0
        for i in range(len(out)):
            if i >= len(self.expected_output):
                fails.append("Got output '%s' when none was expected." % out[i])
                continue
            ln, exp = self.expected_output[i]
            if exp != out[i]:
                fails.append("Expected output '%s' on line %d  and got '%s'."
                             % (exp, ln, out[i]))
        for ln, exp in self.expected_output[len(out):]:
            fails.append("Missing expected output '%s' on line %d." % (exp, ln))
        return fails


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--interp", required=True, help="команда интерпретатора")
    ap.add_argument("--root", default=os.environ.get(
        "CRAFTINGINTERPRETERS", "/home/user/craftinginterpreters"))
    ap.add_argument("--filter", default=None, help="префикс относительно test/")
    ap.add_argument("--lang", default="java")
    ap.add_argument("--json", default=None)
    args = ap.parse_args()
    cmd = args.interp.split()
    root = args.root

    files = []
    for dirpath, _, names in os.walk(os.path.join(root, "test")):
        for n in sorted(names):
            if n.endswith(".lox"):
                files.append(os.path.relpath(os.path.join(dirpath, n), root))
    files.sort()

    passed = failed = skipped = expectations = 0
    fail_details = []
    for path in files:
        if "benchmark" in path:
            continue
        if args.filter and not path.startswith("test/" + args.filter):
            continue
        if suite_state(path, JLOX_TESTS) == "skip":
            skipped += 1
            continue
        t = Test(root, os.path.join(root, path), args.lang)
        if not t.parse():
            skipped += 1
            continue
        expectations += len(t.expected_output) + len(t.expected_errors) \
            + (1 if t.expected_rt else 0)
        fails = t.run(cmd)
        if not fails:
            passed += 1
        else:
            failed += 1
            fail_details.append({"test": path, "fails": fails})
            print("FAIL %s" % path)
            for f in fails:
                print("     %s" % f)
    print("passed=%d failed=%d skipped=%d expectations=%d"
          % (passed, failed, skipped, expectations))
    if args.json:
        json.dump({"passed": passed, "failed": failed, "skipped": skipped,
                   "expectations": expectations, "fails": fail_details},
                  open(args.json, "w"), indent=1)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
