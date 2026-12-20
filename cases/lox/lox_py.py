#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
lox_py.py — зеркало jlox (com.craftinginterpreters.lox, Java) на Python (Кейс C).

Точная модель сканера/парсера/резолвера/интерпретатора из книги
«Crafting Interpreters» (munificent/craftinginterpreters): форматы ошибок
(«[line N] Error at 'tok': msg», «Error at end», runtime «msg\\n[line N]»),
exit-коды (65 компиляция, 70 рантайм, 64 usage), печать чисел как Java
Double.toString с jlox-стриппингом «.0», Java boxed-equals (NaN==NaN true,
+0==-0 false — их isEqual = a.equals(b)), паник-режим synchronize().

Золото: официальный сьют (~265 скриптов) через bench/lox/run_suite.py.
© Корлюков Павел Николаевич (Pavel Karliukou), 2026.
"""
import math
import struct
import sys

# ---------------------------------------------------------------- Lox.java
had_error = False
had_runtime_error = False


def report(line, where, message):
    global had_error
    sys.stderr.write("[line %d] Error%s: %s\n" % (line, where, message))
    had_error = True


def error(line, message):
    report(line, "", message)


def error_tok(token, message):
    if token[0] == "eof":
        report(token[3], " at end", message)
    else:
        report(token[3], " at '%s'" % token[1], message)


class RuntimeErr(Exception):
    def __init__(self, token, message):
        self.token, self.message = token, message


def runtime_error(err):
    global had_runtime_error
    sys.stderr.write("%s\n[line %d]\n" % (err.message, err.token[3]))
    had_runtime_error = True


# ---------------------------------------------------------------- Scanner
KEYWORDS = {"and": "and", "class": "class", "else": "else", "false": "false",
            "for": "for", "fun": "fun", "if": "if", "nil": "nil", "or": "or",
            "print": "print", "return": "return", "super": "super",
            "this": "this", "true": "true", "var": "var", "while": "while"}


class Scanner:
    def __init__(self, src):
        self.src, self.toks = src, []
        self.start = self.current = 0
        self.line = 1

    def scan(self):
        while not self.is_at_end():
            self.start = self.current
            self.scan_token()
        self.toks.append(("eof", "", None, self.line))
        return self.toks

    def is_at_end(self):
        return self.current >= len(self.src)

    def advance(self):
        c = self.src[self.current]
        self.current += 1
        return c

    def add(self, t, literal=None):
        self.toks.append((t, self.src[self.start:self.current], literal, self.line))

    def peek(self):
        return "\0" if self.is_at_end() else self.src[self.current]

    def peek_next(self):
        return "\0" if self.current + 1 >= len(self.src) else self.src[self.current + 1]

    def match(self, expected):
        if self.is_at_end() or self.src[self.current] != expected:
            return False
        self.current += 1
        return True

    def scan_token(self):
        c = self.advance()
        if c in " \r\t":
            return
        if c == "\n":
            self.line += 1
            return
        if c == "(":
            return self.add("(")
        if c == ")":
            return self.add(")")
        if c == "{":
            return self.add("{")
        if c == "}":
            return self.add("}")
        if c == ",":
            return self.add(",")
        if c == ".":
            return self.add(".")
        if c == "-":
            return self.add("-")
        if c == "+":
            return self.add("+")
        if c == ";":
            return self.add(";")
        if c == "*":
            return self.add("*")
        if c == "!":
            return self.add("!=" if self.match("=") else "!")
        if c == "=":
            return self.add("==" if self.match("=") else "=")
        if c == "<":
            return self.add("<=" if self.match("=") else "<")
        if c == ">":
            return self.add(">=" if self.match("=") else ">")
        if c == "/":
            if self.match("/"):
                while self.peek() != "\n" and not self.is_at_end():
                    self.advance()
            else:
                return self.add("/")
            return
        if c == '"':
            return self.string()
        if c.isdigit():
            return self.number()
        if c.isalpha() or c == "_":
            return self.identifier()
        error(self.line, "Unexpected character.")

    def string(self):
        while self.peek() != '"' and not self.is_at_end():
            if self.peek() == "\n":
                self.line += 1
            self.advance()
        if self.is_at_end():
            error(self.line, "Unterminated string.")
            return
        self.advance()  # закрывающая кавычка
        self.add("string", self.src[self.start + 1:self.current - 1])

    def number(self):
        while self.peek().isdigit():
            self.advance()
        if self.peek() == "." and self.peek_next().isdigit():
            self.advance()
            while self.peek().isdigit():
                self.advance()
        self.add("number", float(self.src[self.start:self.current]))

    def identifier(self):
        while self.peek().isalnum() or self.peek() == "_":
            self.advance()
        text = self.src[self.start:self.current]
        self.add(KEYWORDS.get(text, "identifier"))


# ---------------------------------------------------------------- AST (dict-узлы)
# Expr: num/str/lit/nil/var/assign/logical/unary/grouping/call/get/set/
#       this/super/fun
# Stmt: expr/print/var/block/if/while/fun/return/class


class Parser:
    def __init__(self, toks):
        self.toks, self.i = toks, 0

    def peek(self):
        return self.toks[self.i]

    def previous(self):
        return self.toks[self.i - 1]

    def is_at_end(self):
        return self.peek()[0] == "eof"

    def advance(self):
        if not self.is_at_end():
            self.i += 1
        return self.previous()

    def check(self, t):
        return self.peek()[0] == t

    def match(self, *types):
        for t in types:
            if self.check(t):
                self.advance()
                return True
        return False

    def consume(self, t, message):
        if self.check(t):
            return self.advance()
        raise self.error(self.peek(), message)

    def error(self, token, message):
        error_tok(token, message)
        return ParseError()

    def synchronize(self):
        self.advance()
        while not self.is_at_end():
            if self.previous()[0] == ";":
                return
            if self.peek()[0] in ("class", "fun", "var", "for", "if", "while",
                                  "print", "return"):
                return
            self.advance()

    # ---- declarations
    def parse(self):
        stmts = []
        while not self.is_at_end():
            stmts.append(self.declaration())
        return stmts

    def declaration(self):
        try:
            if self.match("class"):
                return self.class_decl()
            if self.match("fun"):
                return self.fun_decl()
            if self.match("var"):
                return self.var_decl()
            return self.statement()
        except ParseError:
            self.synchronize()
            return None

    def class_decl(self):
        name = self.consume("identifier", "Expect class name.")
        superclass = None
        if self.match("<"):
            sname = self.consume("identifier", "Expect superclass name.")
            superclass = {"k": "var", "name": sname, "line": sname[3]}
        self.consume("{", "Expect '{' before class body.")
        methods = []
        while not self.check("}") and not self.is_at_end():
            methods.append(self.function("method"))
        self.consume("}", "Expect '}' after class body.")
        return {"k": "class", "name": name, "superclass": superclass,
                "methods": methods, "line": name[3]}

    def function(self, kind):
        name = self.consume("identifier", "Expect %s name." % kind)
        self.consume("(", "Expect '(' after %s name." % kind)
        params = []
        if not self.check(")"):
            while True:
                if len(params) >= 255:
                    error_tok(self.peek(), "Can't have more than 255 parameters.")
                params.append(self.consume("identifier", "Expect parameter name."))
                if not self.match(","):
                    break
        self.consume(")", "Expect ')' after parameters.")
        self.consume("{", "Expect '{' before %s body." % kind)
        body = self.block()
        return {"k": "fun", "name": name, "params": params, "body": body,
                "line": name[3]}

    def fun_decl(self):
        return self.function("function")

    def var_decl(self):
        name = self.consume("identifier", "Expect variable name.")
        init = None
        if self.match("="):
            init = self.expression()
        self.consume(";", "Expect ';' after variable declaration.")
        return {"k": "var", "name": name, "init": init, "line": name[3]}

    # ---- statements
    def statement(self):
        if self.match("for"):
            return self.for_stmt()
        if self.match("if"):
            return self.if_stmt()
        if self.match("print"):
            return self.print_stmt()
        if self.match("return"):
            return self.return_stmt()
        if self.match("while"):
            return self.while_stmt()
        if self.match("{"):
            return {"k": "block", "stmts": self.block(), "line": self.previous()[3]}
        return self.expr_stmt()

    def for_stmt(self):
        self.consume("(", "Expect '(' after 'for'.")
        if self.match("var"):
            init = self.var_decl()
        elif self.match(";"):
            init = None
        else:
            init = self.expr_stmt()
        cond = None
        if not self.check(";"):
            cond = self.expression()
        self.consume(";", "Expect ';' after loop condition.")
        incr = None
        if not self.check(")"):
            incr = self.expression()
        self.consume(")", "Expect ')' after for clauses.")
        body = self.statement()
        if incr is not None:
            body = {"k": "block", "stmts": [body,
                    {"k": "expr", "expr": incr, "line": 0}], "line": 0}
        if cond is None:
            cond = {"k": "lit", "v": True, "line": 0}
        body = {"k": "while", "cond": cond, "body": body, "line": 0}
        if init is not None:
            body = {"k": "block", "stmts": [init, body], "line": 0}
        return body

    def if_stmt(self):
        self.consume("(", "Expect '(' after 'if'.")
        cond = self.expression()
        self.consume(")", "Expect ')' after if condition.")
        then = self.statement()
        els = self.statement() if self.match("else") else None
        return {"k": "if", "cond": cond, "then": then, "else": els,
                "line": cond.get("line", 0)}

    def print_stmt(self):
        v = self.expression()
        self.consume(";", "Expect ';' after value.")
        return {"k": "print", "expr": v, "line": v.get("line", 0)}

    def return_stmt(self):
        kw = self.previous()
        v = None
        if not self.check(";"):
            v = self.expression()
        self.consume(";", "Expect ';' after return value.")
        return {"k": "return", "keyword": kw, "expr": v, "line": kw[3]}

    def while_stmt(self):
        self.consume("(", "Expect '(' after 'while'.")
        cond = self.expression()
        self.consume(")", "Expect ')' after condition.")
        body = self.statement()
        return {"k": "while", "cond": cond, "body": body, "line": cond.get("line", 0)}

    def expr_stmt(self):
        e = self.expression()
        self.consume(";", "Expect ';' after expression.")
        return {"k": "expr", "expr": e, "line": e.get("line", 0)}

    def block(self):
        stmts = []
        while not self.check("}") and not self.is_at_end():
            stmts.append(self.declaration())
        self.consume("}", "Expect '}' after block.")
        return stmts

    # ---- expressions
    def expression(self):
        return self.assignment()

    def assignment(self):
        e = self.or_()
        if self.match("="):
            equals = self.previous()
            value = self.assignment()
            if e["k"] == "var":
                return {"k": "assign", "name": e["name"], "value": value,
                        "line": equals[3]}
            if e["k"] == "get":
                return {"k": "set", "obj": e["obj"], "name": e["name"],
                        "value": value, "line": equals[3]}
            error_tok(equals, "Invalid assignment target.")   # [no-throw]
        return e

    def or_(self):
        e = self.and_()
        while self.match("or"):
            op = self.previous()
            r = self.and_()
            e = {"k": "logical", "op": "or", "l": e, "r": r, "line": op[3]}
        return e

    def and_(self):
        e = self.equality()
        while self.match("and"):
            op = self.previous()
            r = self.equality()
            e = {"k": "logical", "op": "and", "l": e, "r": r, "line": op[3]}
        return e

    def equality(self):
        e = self.comparison()
        while self.match("!=", "=="):
            op = self.previous()
            r = self.comparison()
            e = {"k": "binary", "op": op[0], "l": e, "r": r, "line": op[3]}
        return e

    def comparison(self):
        e = self.term()
        while self.match(">", ">=", "<", "<="):
            op = self.previous()
            r = self.term()
            e = {"k": "binary", "op": op[0], "l": e, "r": r, "line": op[3]}
        return e

    def term(self):
        e = self.factor()
        while self.match("-", "+"):
            op = self.previous()
            r = self.factor()
            e = {"k": "binary", "op": op[0], "l": e, "r": r, "line": op[3]}
        return e

    def factor(self):
        e = self.unary()
        while self.match("*", "/"):
            op = self.previous()
            r = self.unary()
            e = {"k": "binary", "op": op[0], "l": e, "r": r, "line": op[3]}
        return e

    def unary(self):
        if self.match("!", "-"):
            op = self.previous()
            r = self.unary()
            return {"k": "unary", "op": op[0], "r": r, "line": op[3]}
        return self.call()

    def call(self):
        e = self.primary()
        while True:
            if self.match("("):
                e = self.finish_call(e)
            elif self.match("."):
                name = self.consume("identifier", "Expect property name after '.'.")
                e = {"k": "get", "obj": e, "name": name, "line": name[3]}
            else:
                break
        return e

    def finish_call(self, callee):
        args = []
        if not self.check(")"):
            while True:
                if len(args) >= 255:
                    error_tok(self.peek(), "Can't have more than 255 arguments.")
                args.append(self.expression())
                if not self.match(","):
                    break
        paren = self.consume(")", "Expect ')' after arguments.")
        return {"k": "call", "callee": callee, "paren": paren, "args": args,
                "line": paren[3]}

    def primary(self):
        if self.match("false"):
            return {"k": "lit", "v": False, "line": self.previous()[3]}
        if self.match("true"):
            return {"k": "lit", "v": True, "line": self.previous()[3]}
        if self.match("nil"):
            return {"k": "lit", "v": None, "line": self.previous()[3]}
        if self.match("number", "string"):
            t = self.previous()
            return {"k": "lit", "v": t[2], "line": t[3], "tok": t}
        if self.match("super"):
            kw = self.previous()
            self.consume(".", "Expect '.' after 'super'.")
            m = self.consume("identifier", "Expect superclass method name.")
            return {"k": "super", "keyword": kw, "method": m, "line": kw[3]}
        if self.match("this"):
            return {"k": "this", "keyword": self.previous(),
                    "line": self.previous()[3]}
        if self.match("identifier"):
            t = self.previous()
            return {"k": "var", "name": t, "line": t[3]}
        if self.match("("):
            e = self.expression()
            self.consume(")", "Expect ')' after expression.")
            return {"k": "grouping", "expr": e, "line": e.get("line", 0)}
        raise self.error(self.peek(), "Expect expression.")


class ParseError(Exception):
    pass


# ---------------------------------------------------------------- values
class LoxFunction:
    def __init__(self, decl, closure, is_init=False):
        self.decl, self.closure, self.is_init = decl, closure, is_init

    def arity(self):
        return len(self.decl["params"])

    def call(self, interp, args):
        env = Environment(self.closure)
        for p, a in zip(self.decl["params"], args):
            env.define(p[1], a)
        try:
            interp.execute_block(self.decl["body"], env)
        except Return as r:
            if self.is_init:
                return self.closure.get_at(0, "this")
            return r.value
        if self.is_init:
            return self.closure.get_at(0, "this")
        return None

    def bind(self, instance):
        env = Environment(self.closure)
        env.define("this", instance)
        return LoxFunction(self.decl, env, self.is_init)

    def __repr__(self):
        return "<fn %s>" % (self.decl["name"][1] if self.decl["name"] else None)


class LoxClass:
    def __init__(self, name, superclass, methods):
        self.name, self.superclass, self.methods = name, superclass, methods

    def find_method(self, name):
        if name in self.methods:
            return self.methods[name]
        if self.superclass is not None:
            return self.superclass.find_method(name)
        return None

    def arity(self):
        init = self.find_method("init")
        return 0 if init is None else init.arity()

    def call(self, interp, args):
        instance = LoxInstance(self)
        init = self.find_method("init")
        if init is not None:
            init.bind(instance).call(interp, args)
        return instance

    def __repr__(self):
        return self.name


class LoxInstance:
    def __init__(self, klass):
        self.klass, self.fields = klass, {}

    def get(self, name_tok):
        name = name_tok[1]
        if name in self.fields:
            return self.fields[name]
        method = self.klass.find_method(name)
        if method is not None:
            return method.bind(self)
        raise RuntimeErr(name_tok, "Undefined property '%s'." % name)

    def __repr__(self):
        return "%s instance" % self.klass.name


class Environment:
    def __init__(self, enclosing=None):
        self.enclosing, self.values = enclosing, {}

    def define(self, name, value):
        self.values[name] = value

    def get(self, name_tok):
        name = name_tok[1]
        if name in self.values:
            return self.values[name]
        if self.enclosing is not None:
            return self.enclosing.get(name_tok)
        raise RuntimeErr(name_tok, "Undefined variable '%s'." % name)

    def assign(self, name_tok, value):
        name = name_tok[1]
        if name in self.values:
            self.values[name] = value
            return
        if self.enclosing is not None:
            return self.enclosing.assign(name_tok, value)
        raise RuntimeErr(name_tok, "Undefined variable '%s'." % name)

    def ancestor(self, distance):
        env = self
        for _ in range(distance):
            env = env.enclosing
        return env

    def get_at(self, distance, name):
        return self.ancestor(distance).values.get(name)

    def assign_at(self, distance, name, value):
        self.ancestor(distance).values[name] = value


class Clock:
    def arity(self):
        return 0

    def call(self, interp, args):
        import time
        return time.time()

    def __repr__(self):
        return "<native fn>"


class Return(Exception):
    def __init__(self, value):
        self.value = value


# ---------------------------------------------------------------- Resolver
class Resolver:
    def __init__(self, interp):
        self.interp = interp
        self.scopes = []
        self.current_function = "NONE"      # NONE | FUNCTION | METHOD | INITIALIZER
        self.current_class = "NONE"         # NONE | CLASS | SUBCLASS

    def resolve(self, stmts):
        for s in stmts:
            self.resolve_stmt(s)

    def begin(self):
        self.scopes.append({})

    def end(self):
        self.scopes.pop()

    def declare(self, tok):
        if not self.scopes:
            return
        scope = self.scopes[-1]
        if tok[1] in scope:
            error_tok(tok, "Already a variable with this name in this scope.")
        scope[tok[1]] = False

    def define(self, tok):
        if self.scopes:
            self.scopes[-1][tok[1]] = True

    def resolve_local(self, expr, tok):
        for i in range(len(self.scopes) - 1, -1, -1):
            if tok[1] in self.scopes[i]:
                d = len(self.scopes) - 1 - i
                self.interp.locals[id(expr)] = d
                # для эмиттеров: сдвиг this-скоупов (не создают кадров)
                shift = sum(1 for j in range(i, len(self.scopes))
                            if self.scopes[j].get("this"))
                self.interp.sdist[id(expr)] = d - shift
                return

    def resolve_function(self, fn, kind):
        enclosing = self.current_function
        self.current_function = kind
        self.begin()
        for p in fn["params"]:
            self.declare(p)
            self.define(p)
        self.resolve(fn["body"])
        self.end()
        self.current_function = enclosing

    def resolve_stmt(self, s):
        k = s["k"]
        if k == "class":
            enc = self.current_class
            self.current_class = "CLASS"
            self.declare(s["name"])
            self.define(s["name"])
            if s["superclass"] is not None:
                self.current_class = "SUBCLASS"
                if s["superclass"]["name"][1] == s["name"][1]:
                    error_tok(s["superclass"]["name"],
                              "A class can't inherit from itself.")
                self.resolve_expr(s["superclass"])
                self.begin()
                self.scopes[-1]["super"] = True
            self.begin()
            self.scopes[-1]["this"] = True
            for m in s["methods"]:
                kind = "INITIALIZER" if m["name"][1] == "init" else "METHOD"
                self.resolve_function(m, kind)
            self.end()
            if s["superclass"] is not None:
                self.end()
            self.current_class = enc
        elif k == "fun":
            self.declare(s["name"])
            self.define(s["name"])
            self.resolve_function(s, "FUNCTION")
        elif k == "var":
            self.declare(s["name"])
            if s["init"] is not None:
                self.resolve_expr(s["init"])
            self.define(s["name"])
        elif k == "print":
            self.resolve_expr(s["expr"])
        elif k == "expr":
            self.resolve_expr(s["expr"])
        elif k == "block":
            self.begin()
            self.resolve(s["stmts"])
            self.end()
        elif k == "if":
            self.resolve_expr(s["cond"])
            self.resolve_stmt(s["then"])
            if s["else"]:
                self.resolve_stmt(s["else"])
        elif k == "while":
            self.resolve_expr(s["cond"])
            self.resolve_stmt(s["body"])
        elif k == "return":
            if self.current_function == "NONE":
                error_tok(s["keyword"], "Can't return from top-level code.")
            if s["expr"] is not None:
                if self.current_function == "INITIALIZER":
                    error_tok(s["keyword"],
                              "Can't return a value from an initializer.")
                self.resolve_expr(s["expr"])

    def resolve_expr(self, e):
        k = e["k"]
        if k == "assign":
            self.resolve_expr(e["value"])
            self.resolve_local(e, e["name"])
        elif k == "binary":
            self.resolve_expr(e["l"])
            self.resolve_expr(e["r"])
        elif k == "call":
            self.resolve_expr(e["callee"])
            for a in e["args"]:
                self.resolve_expr(a)
        elif k == "get":
            self.resolve_expr(e["obj"])
        elif k == "set":
            self.resolve_expr(e["value"])
            self.resolve_expr(e["obj"])
        elif k == "grouping":
            self.resolve_expr(e["expr"])
        elif k == "lit":
            pass
        elif k == "logical":
            self.resolve_expr(e["l"])
            self.resolve_expr(e["r"])
        elif k == "unary":
            self.resolve_expr(e["r"])
        elif k == "var":
            if self.scopes and e["name"][1] in self.scopes[-1] \
                    and self.scopes[-1][e["name"][1]] is False:
                error_tok(e["name"],
                          "Can't read local variable in its own initializer.")
            self.resolve_local(e, e["name"])
        elif k == "fun":
            self.resolve_function(e, "FUNCTION")
        elif k == "this":
            if self.current_class == "NONE":
                error_tok(e["keyword"], "Can't use 'this' outside of a class.")
                return
            self.resolve_local(e, e["keyword"])
        elif k == "super":
            if self.current_class == "NONE":
                error_tok(e["keyword"], "Can't use 'super' outside of a class.")
            elif self.current_class != "SUBCLASS":
                error_tok(e["keyword"],
                          "Can't use 'super' in a class with no superclass.")
            self.resolve_local(e, e["keyword"])


# ---------------------------------------------------------------- Interpreter
class Interpreter:
    def __init__(self):
        self.globals = Environment()
        self.globals.define("clock", Clock())
        self.locals = {}
        self.sdist = {}
        self.env = self.globals

    def interpret(self, stmts):
        try:
            for s in stmts:
                self.execute(s)
        except RuntimeErr as e:
            runtime_error(e)

    # ---- statements
    def execute(self, s):
        k = s["k"]
        if k == "print":
            sys.stdout.write("%s\n" % stringify(self.evaluate(s["expr"])))
        elif k == "expr":
            self.evaluate(s["expr"])
        elif k == "var":
            v = self.evaluate(s["init"]) if s["init"] is not None else None
            self.env.define(s["name"][1], v)
        elif k == "block":
            self.execute_block(s["stmts"], Environment(self.env))
        elif k == "if":
            if is_truthy(self.evaluate(s["cond"])):
                self.execute(s["then"])
            elif s["else"]:
                self.execute(s["else"])
        elif k == "while":
            while is_truthy(self.evaluate(s["cond"])):
                self.execute(s["body"])
        elif k == "return":
            v = self.evaluate(s["expr"]) if s["expr"] is not None else None
            raise Return(v)
        elif k == "fun":
            fn = LoxFunction(s, self.env)
            self.env.define(s["name"][1], fn)
        elif k == "class":
            superclass = None
            if s["superclass"] is not None:
                superclass = self.evaluate(s["superclass"])
                if not isinstance(superclass, LoxClass):
                    raise RuntimeErr(s["superclass"]["name"],
                                     "Superclass must be a class.")
            self.env.define(s["name"][1], None)
            if s["superclass"] is not None:
                self.env = Environment(self.env)
                self.env.define("super", superclass)
            methods = {}
            for m in s["methods"]:
                methods[m["name"][1]] = LoxFunction(
                    m, self.env, m["name"][1] == "init")
            klass = LoxClass(s["name"][1], superclass, methods)
            if s["superclass"] is not None:
                self.env = self.env.enclosing
            self.env.assign(s["name"], klass)

    def execute_block(self, stmts, env):
        prev = self.env
        try:
            self.env = env
            for s in stmts:
                self.execute(s)
        finally:
            self.env = prev

    # ---- expressions
    def evaluate(self, e):
        k = e["k"]
        if k == "lit":
            return e["v"]
        if k == "grouping":
            return self.evaluate(e["expr"])
        if k == "unary":
            r = self.evaluate(e["r"])
            if e["op"] == "-":
                self.check_num(e.get("tok") or ("op", "-", None, e["line"]), r)
                return -r
            return not is_truthy(r)
        if k == "binary":
            l = self.evaluate(e["l"])
            r = self.evaluate(e["r"])
            op = e["op"]
            tok = ("op", op, None, e["line"])
            if op == "==":
                return java_equals(l, r)
            if op == "!=":
                return not java_equals(l, r)
            if op == "+":
                if isinstance(l, float) and isinstance(r, float):
                    return l + r
                if isinstance(l, str) and isinstance(r, str):
                    return l + r
                raise RuntimeErr(tok,
                                 "Operands must be two numbers or two strings.")
            if op == "-":
                self.check_nums(tok, l, r)
                return l - r
            if op == "*":
                self.check_nums(tok, l, r)
                return l * r
            if op == "/":
                self.check_nums(tok, l, r)
                return l / r
            if op == ">":
                self.check_nums(tok, l, r)
                return l > r
            if op == ">=":
                self.check_nums(tok, l, r)
                return l >= r
            if op == "<":
                self.check_nums(tok, l, r)
                return l < r
            if op == "<=":
                self.check_nums(tok, l, r)
                return l <= r
        if k == "logical":
            l = self.evaluate(e["l"])
            if e["op"] == "or":
                if is_truthy(l):
                    return l
            else:
                if not is_truthy(l):
                    return l
            return self.evaluate(e["r"])
        if k == "var":
            return self.lookup(e["name"], e)
        if k == "assign":
            v = self.evaluate(e["value"])
            dist = self.locals.get(id(e))
            if dist is not None:
                self.env.assign_at(dist, e["name"][1], v)
            else:
                self.globals.assign(e["name"], v)
            return v
        if k == "call":
            callee = self.evaluate(e["callee"])
            args = [self.evaluate(a) for a in e["args"]]
            if not isinstance(callee, (LoxFunction, LoxClass, Clock)):
                raise RuntimeErr(e["paren"], "Can only call functions and classes.")
            if len(args) != callee.arity():
                raise RuntimeErr(e["paren"], "Expected %d arguments but got %d."
                                 % (callee.arity(), len(args)))
            return callee.call(self, args)
        if k == "get":
            obj = self.evaluate(e["obj"])
            if isinstance(obj, LoxInstance):
                return obj.get(e["name"])
            raise RuntimeErr(e["name"], "Only instances have properties.")
        if k == "set":
            obj = self.evaluate(e["obj"])
            if not isinstance(obj, LoxInstance):
                raise RuntimeErr(e["name"], "Only instances have fields.")
            v = self.evaluate(e["value"])
            obj.fields[e["name"][1]] = v
            return v
        if k == "fun":
            return LoxFunction(e, self.env)
        if k == "this":
            return self.lookup(e["keyword"], e)
        if k == "super":
            dist = self.locals[id(e)]
            superclass = self.env.get_at(dist, "super")
            obj = self.env.get_at(dist - 1, "this")
            method = superclass.find_method(e["method"][1])
            if method is None:
                raise RuntimeErr(e["method"],
                                 "Undefined property '%s'." % e["method"][1])
            return method.bind(obj)
        raise AssertionError("неизвестный узел %r" % k)

    def lookup(self, tok, e):
        dist = self.locals.get(id(e))
        if dist is not None:
            return self.env.get_at(dist, tok[1])
        return self.globals.get(tok)

    @staticmethod
    def check_num(tok, v):
        if isinstance(v, float):
            return
        raise RuntimeErr(tok, "Operand must be a number.")

    @staticmethod
    def check_nums(tok, a, b):
        if isinstance(a, float) and isinstance(b, float):
            return
        raise RuntimeErr(tok, "Operands must be numbers.")


def is_truthy(v):
    return v is not None and v is not False


def java_equals(a, b):
    """Их isEqual = a.equals(b): Double — побитово (NaN==NaN, 0!=-0)."""
    if a is None and b is None:
        return True
    if a is None:
        return False
    if isinstance(a, float) and isinstance(b, float):
        return struct.pack(">d", a) == struct.pack(">d", b)
    return a is b or (type(a) is type(b) and a == b
                      and not isinstance(a, (LoxFunction, LoxClass, LoxInstance)))


def java_double_to_string(v):
    """Java Double.toString (JDK21: shortest round-trip) без jlox-стриппинга."""
    if v != v:
        return "NaN"
    if v == math.inf:
        return "Infinity"
    if v == -math.inf:
        return "-Infinity"
    neg = math.copysign(1.0, v) < 0
    if v == 0:
        return "-0.0" if neg else "0.0"
    av = abs(v)
    s = repr(av)                      # shortest round-trip, как JDK21
    if "e" in s:
        mant, ex = s.split("e")
        ex = int(ex)
    else:
        mant, ex = s, 0
    if "." in mant:
        ip, fp = mant.split(".")
    else:
        ip, fp = mant, ""
    fp = fp.rstrip("0")
    all_d = ip + fp
    int_v = all_d.lstrip("0") or "0"
    k = ex - len(fp) + (len(int_v) - 1)     # позиция точки после 1-й цифры
    digits = int_v.rstrip("0") or "0"
    out = "-" if neg else ""
    if -3 <= k < 7:
        if k < 0:
            body = "0." + "0" * (-k - 1) + digits
        elif k >= len(digits) - 1:
            body = digits + "0" * (k - (len(digits) - 1)) + ".0"
        else:
            body = digits[:k + 1] + "." + digits[k + 1:]
    else:
        body = digits[0] + "." + (digits[1:] or "0") + "E%d" % k
    return out + body


def stringify(v):
    if v is None:
        return "nil"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float):
        text = java_double_to_string(v)
        if text.endswith(".0"):
            text = text[:-2]
        return text
    return str(v)


# ------------------------------------------------- эмиттер AST-термов (субстрат)
def emit_term(stmts, interp):
    """Термы для lox_eval.ref (--input term). dist = NUM, #-1 = глобаль."""
    def q(s):
        if "'" in s:
            return '"' + s.replace("\\", "\\\\").replace('"', '\\"') \
                          .replace("\n", "\\n").replace("\t", "\\t") + '"'
        return "'" + s + "'"

    def num(v):
        return "#%.17g" % v

    scopes = []   # стек областей: 1 = this-скоуп метода, 0 = прочие
                  # (зеркало стека Resolver: блок/функция/this+params/супер-скоуп)

    def dist(e):
        d = interp.sdist.get(id(e))
        if d is None:
            return "#-1"
        # сдвиг this-скоупов применён в Resolver (interp.sdist)
        return "#%d" % d

    def ex(e):
        k = e["k"]
        if k == "lit":
            v = e["v"]
            if v is None:
                return "(nl)"
            if v is True:
                return "(bt)"
            if v is False:
                return "(bf)"
            if isinstance(v, str):
                return "(str %s)" % q(v)
            return "(num %s)" % num(v)
        if k == "var":
            return "(ev %s %s #%d)" % (q(e["name"][1]), dist(e), e["line"])
        if k == "assign":
            return "(asg %s %s #%d (%s))" % (q(e["name"][1]), dist(e),
                                            e["line"], ex(e["value"]))
        if k == "logical":
            return "(lg %s (%s) (%s))" % (q(e["op"]), ex(e["l"]), ex(e["r"]))
        if k == "binary":
            return "(bn %s (%s) (%s) #%d)" % (q(e["op"]), ex(e["l"]),
                                             ex(e["r"]), e["line"])
        if k == "unary":
            return "(un %s (%s) #%d)" % (q(e["op"]), ex(e["r"]), e["line"])
        if k == "grouping":
            return ex(e["expr"])
        if k == "call":
            args = " ".join(ex(a) for a in e["args"])
            return "(ca (%s) (%s) #%d)" % (ex(e["callee"]), args, e["line"])
        if k == "get":
            return "(gt (%s) %s #%d)" % (ex(e["obj"]), q(e["name"][1]),
                                        e["line"])
        if k == "set":
            return "(st (%s) %s (%s) #%d)" % (ex(e["obj"]), q(e["name"][1]),
                                             ex(e["value"]), e["line"])
        if k == "fun":
            ps = " ".join(p[1] for p in e["params"])
            scopes.append(0)
            body = " ".join(st_(s) for s in e["body"])
            scopes.pop()
            return "(fn (%s) (%s))" % (ps, body)
        if k == "this":
            return "(th %s #%d)" % (dist(e), e["line"])
        if k == "super":
            return "(su %s %s #%d)" % (dist(e), q(e["method"][1]), e["line"])
        raise AssertionError("emit: %r" % k)

    def st_(s):
        k = s["k"]
        if k == "print":
            return "(sp (%s))" % ex(s["expr"])
        if k == "expr":
            return "(se (%s))" % ex(s["expr"])
        if k == "var":
            init = "(%s)" % ex(s["init"]) if s["init"] is not None else "()"
            return "(sv %s %s)" % (q(s["name"][1]), init)
        if k == "block":
            scopes.append(0)
            body = " ".join(st_(x) for x in s["stmts"])
            scopes.pop()
            return "(sb (%s))" % body
        if k == "if":
            els = "(%s)" % st_(s["else"]) if s["else"] else "()"
            return "(si (%s) (%s) %s)" % (ex(s["cond"]), st_(s["then"]), els)
        if k == "while":
            return "(sw (%s) (%s))" % (ex(s["cond"]), st_(s["body"]))
        if k == "fun":
            ps = " ".join(p[1] for p in s["params"])
            scopes.append(0)
            body = " ".join(st_(x) for x in s["body"])
            scopes.pop()
            return "(sf %s (%s) (%s))" % (q(s["name"][1]), ps, body)
        if k == "return":
            v = "(%s)" % ex(s["expr"]) if s["expr"] is not None else "()"
            return "(sr %s)" % v
        if k == "class":
            sup = "(%s)" % ex(s["superclass"]) if s["superclass"] else "()"
            if s["superclass"]:
                scopes.append(0)      # супер-скоуп (как у Resolver)
            meths = []
            for m in s["methods"]:
                ps = " ".join(p[1] for p in m["params"])
                scopes.append(1)      # this-скоуп метода
                scopes.append(0)      # params-скоуп метода
                body = " ".join(st_(x) for x in m["body"])
                scopes.pop()
                scopes.pop()
                meths.append("(sm %s (%s) (%s))"
                             % (q(m["name"][1]), ps, body))
            if s["superclass"]:
                scopes.pop()
            return "(sc %s %s (%s))" % (q(s["name"][1]), sup, " ".join(meths))
        raise AssertionError("emit stmt: %r" % k)

    return "(prog (%s))" % " ".join(st_(s) for s in stmts if s is not None)


# ---------------------------------------------------------------- main
def run(src):
    global had_error
    toks = Scanner(src).scan()
    stmts = Parser(toks).parse()
    if had_error:
        return
    interp = Interpreter()
    Resolver(interp).resolve(stmts)
    if had_error:
        return
    interp.interpret(stmts)


def main():
    args = sys.argv[1:]
    mode = "run"
    rest = []
    for a in args:
        if a == "--term":
            mode = "term"
        else:
            rest.append(a)
    args = rest
    if len(args) != 1:
        sys.stderr.write("Usage: lox_py [--term] [script]\n")
        sys.exit(64)
    try:
        src = open(args[0]).read()
    except OSError:
        sys.stderr.write("Could not open file.\n")
        sys.exit(65)
    if mode == "term":
        toks = Scanner(src).scan()
        stmts = Parser(toks).parse()
        if had_error:
            sys.exit(65)
        interp = Interpreter()
        Resolver(interp).resolve(stmts)
        if had_error:
            sys.exit(65)
        print(emit_term(stmts, interp))
        return
    run(src)
    if had_error:
        sys.exit(65)
    if had_runtime_error:
        sys.exit(70)


if __name__ == "__main__":
    main()
