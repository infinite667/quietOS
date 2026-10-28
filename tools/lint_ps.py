#!/usr/bin/env python3
"""
Tiny PowerShell sanity checker (there is no PowerShell in the build environment).
Tokenises strings and comments properly, then checks: ASCII only, balanced { } ( ) [ ], no unterminated strings.
It is NOT a parser; it catches typos, not logic errors.
"""
import glob
import sys


def check(path):
    s = open(path, encoding="utf-8").read()
    problems = []
    if any(ord(c) > 127 for c in s):
        problems.append("non-ASCII characters (Windows PowerShell 5.1 reads BOM-less files as ANSI)")
    stack, i, n, line = [], 0, len(s), 1
    pairs = {")": "(", "]": "[", "}": "{"}
    while i < n:
        c = s[i]
        if c == "\n":
            line += 1
        # here-strings
        if s.startswith("@'", i) and s[i + 2:i + 3] in ("\n", "\r"):
            j = s.find("\n'@", i)
            if j < 0:
                problems.append(f"line {line}: unterminated here-string")
                break
            line += s.count("\n", i, j + 1)
            i = j + 3
            continue
        if s.startswith('@"', i) and s[i + 2:i + 3] in ("\n", "\r"):
            j = s.find('\n"@', i)
            if j < 0:
                problems.append(f"line {line}: unterminated here-string")
                break
            line += s.count("\n", i, j + 1)
            i = j + 3
            continue
        if c == "#":
            while i < n and s[i] != "\n":
                i += 1
            continue
        if c == "'":
            i += 1
            while i < n:
                if s[i] == "'" and s[i + 1:i + 2] == "'":
                    i += 2
                    continue
                if s[i] == "'":
                    break
                if s[i] == "\n":
                    line += 1
                i += 1
            else:
                problems.append(f"line {line}: unterminated single-quoted string")
            i += 1
            continue
        if c == '"':
            i += 1
            while i < n:
                if s[i] == "`":
                    i += 2
                    continue
                if s[i] == '"' and s[i + 1:i + 2] == '"':
                    i += 2
                    continue
                if s[i] == '"':
                    break
                if s[i] == "\n":
                    line += 1
                i += 1
            else:
                problems.append(f"line {line}: unterminated double-quoted string")
            i += 1
            continue
        if c in "([{":
            stack.append((c, line))
        elif c in ")]}":
            if not stack or stack[-1][0] != pairs[c]:
                problems.append(f"line {line}: unmatched '{c}'")
            else:
                stack.pop()
        i += 1
    for c, ln in stack:
        problems.append(f"line {ln}: '{c}' never closed")
    return problems


if __name__ == "__main__":
    bad = 0
    for f in sorted(sys.argv[1:] or glob.glob("menu/**/*.ps1", recursive=True)):
        p = check(f)
        print(("OK   " if not p else "FAIL ") + f)
        for x in p:
            print("     " + x)
        bad += bool(p)
    sys.exit(1 if bad else 0)
