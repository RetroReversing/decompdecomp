"""Locals a function reads and nothing sets: what a fit may not make of C that sets them (app/twin_adapt.py).

A step that drops a statement is judged by its score alone, and a local without its value often scores lower: the compiler
leaves out what computed it, and reads whatever the register held. The C then says less than it did, and whoever goes on from
it (an agent, a repair) has lost what the statement said.

Read from the text, so it errs towards "set": a local whose address is taken, an array handed on by name, or one written at an
index that isn't a number may be set anywhere.
"""
from __future__ import annotations

import re

from ..forks import csource
from . import regional_adapt

NAME = r'[A-Za-z_]\w*'
NOT_TYPES = r'(?!(?:return|goto|else|case|default|extern|static|typedef|sizeof|do|break|continue)\b)'
# (Between the type and the name each blank or `*` has one way to be read. As `(?:\**\s*...)*` a run of n blanks, which is what
# a comment becomes here, had 2^n: 20 took 0.2 s, 40 would take days, with the interpreter lock held.)
DECLARED = re.compile(rf'\s*{NOT_TYPES}((?:(?:unsigned|signed|const|volatile|register|auto|struct|union|enum|long|short|int|char)\s+)*{NAME})'
                      rf'(?=[\s*])((?:[\s*]|(?:const|volatile)\s)*{NAME}\s*(?:\[[^\]]*\]\s*)*(?:=.*|,.*)?)$', re.S)
DECLARATOR = re.compile(rf'[\s*]*(?:(?:const|volatile)\s+)*({NAME})\s*((?:\[[^\]]*\]\s*)*)')
STEP = re.compile(rf'\s*(?:\.\s*({NAME})|\[\s*(\w+)\s*\]|(\[))')
ASSIGNED = re.compile(r'\s*=(?!=)')
NUMBER = re.compile(r'(?:0[xX][0-9a-fA-F]+|\d+)[uUlL]*')


# `*(int *) ((char *) &x + 0x8)`, as twin_statements writes a read of the frame: unless assigned to, it reads x and no more.
READ_BEFORE = re.compile(r'\*\s*\(\s*[\w ]+?[\s*]*\*\s*\)\s*\(\s*\(\s*char\s*\*\s*\)\s*&\s*$')
READ_AFTER = re.compile(r'\s*(?:\+\s*(?:0[xX][0-9a-fA-F]+|\d+)\s*)?\)(?!\s*=(?!=))')


def _parts(text):
    """The text cut at the commas outside brackets, with where each part starts."""
    depth, start, out = 0, 0, []
    for at, char in enumerate(text):
        depth += (char in '([{') - (char in ')]}')
        if char == ',' and not depth:
            out.append((start, text[start:at]))
            start = at + 1
    return [*out, (start, text[start:])]


def _body(source, function):
    span = csource.find(source, function)
    code = regional_adapt._code_only(source)[span[0]:span[1]] if span else ''
    return code[code.find('{') + 1:] if '{' in code else ''


def _declared(body):
    """({local: whether it is an array}, where the names stand in their declarations)."""
    found, places, start = {}, set(), 0
    for end in [m.start() for m in re.finditer(r'[;{}]', body)]:
        m = DECLARED.match(body[start:end])
        # (`s32 a[2] = { 1, 2 }` ends at its brace here: still a declaration, with its value)
        for at, text in _parts(m[2]) if m else ():
            if one := DECLARATOR.match(text):
                found[one[1]] = found.get(one[1], False) or bool(one[2])
                places.add((start + m.start(2) + at + one.start(1), one.end() - one.start(1)))
        start = end + 1
    return found, dict(places)


def _path(body, at):
    """(the members and numbered elements named from here on, up to an index that is no number; where the whole ends)."""
    path = []
    while m := STEP.match(body, at):
        if m[3] or m[2] and not NUMBER.fullmatch(m[2]):
            depth, at = 0, body.index('[', at)
            for k in range(at, len(body)):
                depth += (body[k] == '[') - (body[k] == ']')
                if not depth:
                    break
            return path, _path(body, k + 1)[1]
        path.append(m[1] or int(re.sub(r'[uUlL]+$', '', m[2]), 0))
        at = m.end()
    return path, at


def _address(before):
    """Whether what follows has its address taken: `&x`, not `a & x` (`(s32) &x` and `(a) & x` read the same: an address)."""
    before = before.rstrip(' \t\n(')
    if not before.endswith('&') or before.endswith('&&'):
        return False
    return not re.search(r'[\w\]]$', before[:-1].rstrip()) or bool(re.search(r'\breturn\s*$', before[:-1]))


def names(text) -> set[str]:
    return set(re.findall(NAME, text))


def declared(source, function) -> set[str]:
    return set(_declared(_body(source, function))[0])


def unset(source, function) -> set[tuple]:
    """{(local, member or numbered element, ...)} that the function reads and nothing in it sets."""
    body = _body(source, function)
    found, places = _declared(body)
    sets, reads = set(), set()
    for m in re.finditer(rf'(?<![\w.])(?<!->){NAME}', body):
        name = m[0]
        if name not in found:
            continue
        if m.start() in places:
            if ASSIGNED.match(body, m.start() + places[m.start()]):
                sets.add((name,))
            continue
        path, end = _path(body, m.end())
        whole, before = (name, *path), body[max(0, m.start() - 400):m.start()]
        if READ_BEFORE.search(before) and READ_AFTER.match(body, end):
            reads.add(whole)
        elif _address(before) or re.search(r'\b(?:asm|__asm__)\b[^;]*$', before) or found[name] and end == m.end():
            sets.add(whole)  # (or read there: nobody can tell)
        elif ASSIGNED.match(body, end):
            sets.add(whole)
        else:
            reads.add(whole)
    return {one for one in reads if not any(one[:len(s)] == s or s[:len(one)] == one for s in sets if s[0] == one[0])}


STEPPED = re.compile(rf'(?<![\w.>])({NAME})\s*(?:\+\+|--|[+-]=\s*{NUMBER.pattern}\s*[;)])|(?:\+\+|--)\s*({NAME})(?![\w\[.]|->)'
                     rf'|(?<![\w.>])({NAME})\s*=[^;=]*?(?<![\w.>])\3\s*[+-]\s*{NUMBER.pattern}\)*\s*;')


def stepped(source, function):
    """The names a loop of `function` steps by a constant."""
    body, out = _body(source, function), set()
    for loop in re.finditer(r'\b(?:do|while|for)\b', body):
        opening = body.find('{', loop.end())
        if opening < 0 or ';' in body[loop.end():opening] and not loop[0] == 'for':
            continue
        depth = 0
        for end in range(opening, len(body)):
            depth += (body[end] == '{') - (body[end] == '}')
            if not depth:
                break
        for found in STEPPED.finditer(body, loop.end(), end + 1):
            out.add(found[1] or found[2] or found[3])
    return out


def unstepped(source, function, steps):
    """Those of `steps` that `source` still reads and no loop steps: without its step a loop reads one element for ever."""
    body = _body(source, function)
    return {name for name in set(steps) - stepped(source, function) if len(re.findall(rf'(?<![\w.>]){name}\b', body)) > 1}
