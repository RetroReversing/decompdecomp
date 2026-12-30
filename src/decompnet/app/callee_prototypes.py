"""Prototypes of a function's matched callees, for its machine draft.

The shared header often doesn't declare a function that is already matched: its prototype is only in its own source.
m2c then guesses the parameters from the caller's registers and stack words, so floats passed to the callee came out
as integers and bytes as words. A spawn routine of 896 instructions that calls a matched 18-parameter function drafted
at 25161 without the prototype and 635 with it (0 after three library steps).

The prototype is a hypothesis for the draft only (like return_contract_evidence): it is given to m2c and, marked so
seeds.generate_from_asm keeps it, written into the draft's own source (m2c declares nothing it was given), never into
the shared header. A definition whose types the draft can't name is left out.

Two more things the matched C cannot say for itself:
- A matched pass-through stub, `void f32Sqrt(void) { sqrtf(); }`, is exact bytes but not the interface: the argument and
  the result pass through in $f12 and $f0. Declared from it, m2c reads `f32Sqrt();`, drops the argument as dead code and
  tests an unset $f0 (a 188-instruction sphere test lost 9 instructions of C). The libm function it forwards to gives the
  prototype; any other forwarded function gives none, so m2c reads the callers' registers.
- The function's own parameters, from its matched callers: a target using $f12 as a scratch register makes m2c invent a
  float first parameter and type the object pointer `f32` (a 202-instruction state machine, 2766 against a draft of 255).
  A caller passing a pointer or integer first means no parameter is in $f12 (O32), so m2c gets the callers' types, and
  a further $a register spilled at entry is `float` when its home is read with `lwc1`.

An unmatched callee has no C at all, and m2c gives it whatever the caller's registers hold: a float left in $f12 and
$f14 from the arithmetic before the call was passed as its first two arguments, in front of the pointers in $a0/$a1.
Its own code says which registers it reads (`Arch.entry_arguments`): where it reads $a registers and neither float
register, and the draft passes a float first, `from_registers` declares it with pointers only (a 44-instruction
function: 520 with m2c's guess, 0 with that). The other way round, where its code reads $f12 (and perhaps $f14) and
no $a register and no double anywhere, and m2c's guess is anything else (integers or pointers left in $a0 passed beside or instead of the
floats), it is declared `f32` for each float register it reads.

ROM projects only: a project-mode draft has its source file's own headers (ROADMAP.md).
"""
import re

from .. import arch
from ..forks.csource import _blank, find
from ..seeds import CALLEE_MARK
from . import call_signatures, xref_evidence

LIMIT = 24
_BUILTIN = {'void', 'char', 'short', 'int', 'long', 'float', 'double', 'signed', 'unsigned'}
_QUALIFIERS = {'const', 'volatile', 'register'}
_JAL = re.compile(r'\bjal\s+([A-Za-z_]\w*)')
# the libm functions a stub forwards to, as C spells them
_LIBM = {**dict.fromkeys(('sqrtf', 'sinf', 'cosf', 'tanf', 'fabsf', 'floorf', 'ceilf'), ('float', ['float'])),
         **dict.fromkeys(('atan2f', 'fmodf', 'powf'), ('float', ['float', 'float'])),
         **dict.fromkeys(('sqrt', 'sin', 'cos', 'tan', 'fabs'), ('double', ['double']))}
_CALLERS = 8
_EMPTY = re.compile(r'[\s;]*(?:return\s*;[\s;]*)?')


def _type(text, header, named):
    """The type of one return value or parameter as the draft can spell it, or None. A pointer to a type only the
    callee's source declares becomes `void *`; typedef names the header declares are collected in `named`."""
    stars = text.count('*') + text.count('[')
    words = [w for w in re.sub(r'\[[^\]]*\]|\*', ' ', text).split() if w not in _QUALIFIERS]
    if not words or any(not re.fullmatch(r'[A-Za-z_]\w*', w) for w in words):
        return None
    unknown = []
    for word in words:
        if word in _BUILTIN:
            continue
        if re.search(rf'\btypedef\b[^;{{}}()]*[\s*]{word}\s*;', header):
            named.add(word)
        else:
            unknown.append(word)
    if unknown:
        return 'void ' + '*' * stars if stars else None
    return ' '.join(words) + (' ' + '*' * stars if stars else '')


def prototype(source, name, header):
    """(prototype, typedef names it needs) of `name`'s definition in `source`, or None."""
    span = find(source, name) if source else None
    if not span:
        return None
    text = _blank(source[span[0]:span[1]])
    head = re.match(rf'\s*([^(){{}};=#]*?)\b{re.escape(name)}\s*\(([^(){{}};]*)\)\s*\{{', text)
    if not head or re.search(r'\b(?:static|inline|extern)\b', head[1]):
        return None
    named = set()
    returns = _type(head[1], header, named)
    parameters = head[2].strip()
    # `f(f32 x, s32 fmt, ...)`: o32 passes a variadic function's floats in $a0-$a3, so without the `...` the caller's
    # code can't come out right
    variadic = re.search(r',\s*\.\.\.\s*$', parameters)
    parameters = parameters[:variadic.start()].strip() if variadic else parameters
    if returns is None or not parameters or '...' in parameters:
        return None
    types = ['void']
    if parameters == 'void' and _EMPTY.fullmatch(text[head.end():text.rfind('}')]):
        return None  # an empty body is no evidence of the parameters
    if parameters != 'void':
        types = []
        for parameter in parameters.split(','):
            # the name is the last word (with any array brackets); an unnamed parameter is not a definition's
            match = re.fullmatch(r'(.*?[\s*])[A-Za-z_]\w*\s*(\[[^\]]*\])?', parameter.strip(), re.S)
            kind = _type(match[1] + (match[2] or ''), header, named) if match else None
            if kind is None:
                return None
            types.append(kind)
        if variadic:
            types.append('...')
    return f'{returns} {name}({", ".join(types)});', named


def empty_definition(source, name):
    """Whether the definition is `f(void)` with nothing in it: exact bytes, but no evidence of its parameters."""
    span = find(source, name) if source else None
    hit = span and re.match(rf'[^{{]*\b{re.escape(name)}\s*\(\s*void\s*\)\s*\{{', _blank(source[span[0]:span[1]]))
    text = _blank(source[span[0]:span[1]]) if span else ''
    return bool(hit and _EMPTY.fullmatch(text[hit.end():text.rfind('}')]))


def forwarded(source, name):
    """The function a `void name(void) { g(); }` (or `return g();`) stub passes its registers on to, or None."""
    span = find(source, name) if source else None
    if not span:
        return None
    stub = re.fullmatch(rf'\s*(?:void|[A-Za-z_]\w*)\s+{re.escape(name)}\s*\(\s*(?:void)?\s*\)\s*'
                        rf'\{{\s*(?:return\s+)?([A-Za-z_]\w*)\s*\(\s*\)\s*;\s*\}}\s*',
                        _blank(source[span[0]:span[1]]))
    return stub[1] if stub and stub[1] != name else None


def _kinds(text):
    """{name: 'void *' | 'float' | 'int'} of the parameters and locals a function's text declares."""
    out = {}
    for hit in re.finditer(r'(?<![\w.>])([A-Za-z_]\w*)\s*(\**)\s*(?<![\w.>])([A-Za-z_]\w*)\s*(\[[^\]]*\])?(?=\s*[,;)=])',
                           text):
        kind, stars, name, array = hit.groups()
        if kind in ('return', 'goto', 'case', 'else', 'sizeof'):
            continue
        out[name] = 'void *' if stars or array else 'float' if kind in ('f32', 'float') else 'int'
    return out


def _argument(text, kinds):
    if text.startswith('&'):
        return 'void *'
    if re.fullmatch(r'-?(?:\d+\.\d*|\.\d+)[fF]', text):
        return 'float'
    return kinds.get(text)


def _spilled(asm):
    """{argument position: type} of the $a1..$a3 the target stores to the stack before its first call or branch."""
    homes = {}
    for line in asm.splitlines():
        code = re.sub(r'/\*.*?\*/', ' ', line).strip()
        if re.match(r'(?:j|b)\w*\b', code):
            break
        if hit := re.match(r'sw\s+\$a([1-3])\s*,\s*(0x[0-9A-Fa-f]+|\d+)\(\$sp\)', code):
            homes.setdefault(int(hit[1]), hit[2])
    out = {}
    for position, home in homes.items():
        read = re.findall(rf'\b(lw|lwc1)\s+\$\w+\s*,\s*{home}\(\$sp\)', asm)
        out[position] = 'float' if 'lwc1' in read else 'int'  # (lw reads only pass it on)
    return out


def own_prototype(net, proj, fn, asm, header):
    """A prototype of `fn` itself for its draft (module docstring), or '' when nothing says more than m2c's guess."""
    name = fn['name']
    if (not hasattr(net, 'xrefs') or not re.search(r'\$(?:fa0|f12)\b', asm or '')
            or re.search(rf'\b{re.escape(name)}\b', _blank(header))):
        return ''
    refs = net.xrefs(proj, fn)
    calls = []
    for address in sorted(refs.get('called_by', {}).get(fn['vram'], ()))[:_CALLERS]:
        row = xref_evidence.row(net, proj, refs, address)
        if not row or row['status'] != 'matched' or not row['matched_source']:
            continue
        text = call_signatures.body(row['matched_source'], row['name'])
        kinds = _kinds(text)
        calls += [([_argument(a, kinds) for a in c['args']], c['used'])
                  for c in call_signatures.calls(text, {name})]
    if not calls or len({len(args) for args, _ in calls}) != 1:
        return ''
    types = []
    for position in zip(*(args for args, _ in calls)):
        known = {kind for kind in position if kind}
        if len(known) != 1:
            return ''
        types.append(known.pop())
    if not types or types[0] == 'float':
        return ''  # a float first: the next may be in $f14, which this does not read
    spilled = _spilled(asm)
    while len(types) in spilled:
        types.append(spilled[len(types)])
    returns = 'int' if any(used for _, used in calls) else 'void'
    return f'{returns} {name}({", ".join(types)});'


_LINE = re.compile(r'^\s*(?:/\*.*?\*/\s*)?([a-z][a-z0-9.]*)(?:\s+(.*?))?\s*$')
_WRITES_FIRST_NOT = re.compile(r'(?:sw[lr]?|s[bhd]|swc1|sdc1|b\w*|j\w*|mult\w*|div\w*|mt\w+|ctc1|c\..*|t\w*)$')


def result_read(asm, name):
    """Whether the code after a call of `name` reads $v0 before anything sets it: the callee hands a value back. A callee
    matched as `void` can do that (its bytes are the same), and declaring it so made m2c give the value to the next call.
    Read in line order up to a label, a branch or the next call's delay slot."""
    lines = (asm or '').splitlines()
    for at, line in enumerate(lines):
        call = _LINE.match(line)
        if not call or call[1] != 'jal' or call[2] != name:
            continue
        last = None
        for after in lines[at + 1:]:
            if after.rstrip().endswith(':'):
                break
            hit = _LINE.match(after)
            if not hit:
                continue
            if last is None:  # (the call's own delay slot runs before it)
                last = 0
                continue
            operation, operands = hit[1], (hit[2] or '').split(',')
            first_is_read = bool(_WRITES_FIRST_NOT.match(operation))
            if any(re.search(r'\$(?:v0|2)\b', o) for o in operands[0 if first_is_read else 1:]):
                return True
            if last or not first_is_read and re.match(r'\s*\$(?:v0|2)\b', operands[0]):
                break
            last = int(operation[0] in 'bj' and operation != 'break')
    return False


def of_callees(net, proj, fn, asm, header):
    """([prototype lines], {typedef names}) of the matched functions `fn` calls that the header doesn't declare."""
    blank = _blank(header)
    names = sorted({n for n in _JAL.findall(asm or '') if n != fn['name']
                    and not re.search(rf'\b{re.escape(n)}\b', blank)})[:LIMIT]
    if not names:
        return [], set()
    marks = ','.join('?' * len(names))
    rows = net.project_store(proj['id']).all(
        f"SELECT name, matched_source FROM functions WHERE project_id=? AND status='matched' AND name IN ({marks}) "
        'ORDER BY name', proj['id'], *names)
    lines, needed = [], set()
    for row in rows:
        if target := forwarded(row['matched_source'], row['name']):
            if target in _LIBM:
                returns, parameters = _LIBM[target]
                lines.append(f"{returns} {row['name']}({', '.join(parameters)}); {CALLEE_MARK}")
            continue
        if found := prototype(row['matched_source'], row['name'], blank):
            if found[0].startswith('void ') and not found[0].startswith('void *') and result_read(asm, row['name']):
                continue  # (m2c reads the use instead)
            lines.append(f'{found[0]} {CALLEE_MARK}')
            needed |= found[1]
    return lines, needed


_EXTERN = r'(?m)^[^\s/#][^\n;(]*?\b{name}\(([^()\n]*)\);[ \t]*/\* extern \*/'


# an instruction that leaves a value in $f0: what a callee that returns a float must do
_SETS_F0 = re.compile(r'\b(?!swc1|sdc1|c\.)[a-z]+(?:\.[a-z]+)*\s+\$(?:fv0|f0)\b|\b[md]mtc1\s+\$\w+\s*,\s*\$(?:fv0|f0)\b')
_FLOAT = re.compile(r'f(?:32|64)\b')
_A_REGISTER = re.compile(r'\$(?:a[0-3]|[4-7])\b')  # (the entry path is a lower bound: a later block may read one)
_DOUBLE = re.compile(r'\.d\b[^\n]*\$(?:fa[01]|f1[24])\b')


def from_registers(net, proj, fn, draft, context):
    """([prototype lines]) for the unmatched callees whose guessed parameters are not the registers their code reads
    (module docstring)."""
    reader = getattr(arch.get(proj['arch']), 'entry_arguments', None)
    body = call_signatures.body(draft, fn['name']) or ''
    if not reader or not body:
        return []
    declared = _blank(context)
    guessed = {}
    for name in sorted({c['callee'] for c in call_signatures.calls(body)} - {fn['name']}):
        extern = re.search(_EXTERN.format(name=re.escape(name)), draft)
        if extern and not re.search(rf'\b{re.escape(name)}\s*\(', declared):
            guessed[name] = [p.strip() for p in extern[1].split(',') if p.strip() not in ('', 'void')]
    if not guessed:
        return []
    store = net.project_store(proj['id'])
    matched = {row['name'] for row in store.all(
        f"SELECT name FROM functions WHERE project_id=? AND status='matched' AND name IN ({','.join('?' * len(guessed))})",
        proj['id'], *guessed)}
    lines = []
    for name, listing in sorted(call_signatures.unmatched_listings(store, proj, list(guessed), matched).items())[:LIMIT]:
        entry = reader(listing) or {}
        registers, parameters = set(entry.get('registers') or ()), guessed[name]
        if not entry.get('count'):
            continue
        used = any(c['used'] for c in call_signatures.calls(body, {name}))
        returns = 'int' if used else 'void'
        if '$f12' in registers and registers <= {'$f12', '$f14'}:
            code = re.sub(r'/\*.*?\*/', ' ', listing)
            if _A_REGISTER.search(code) or _DOUBLE.search(code):
                continue
            floats = len(registers)
            if len(parameters) == floats and all(map(_FLOAT.match, parameters)):
                continue
            if used and _SETS_F0.search(listing):
                returns = 'f32'
            lines.append(f"{returns} {name}({', '.join(['f32'] * floats)}); {CALLEE_MARK}")
        elif not {'$f12', '$f14'} & registers and parameters and _FLOAT.match(parameters[0]):
            # (what m2c passed after the floats is kept: `count` is only what the callee reads before it writes or calls)
            count = max(entry['count'], sum(not _FLOAT.match(p) for p in parameters))
            lines.append(f"{returns} {name}({', '.join(['void *'] * count)}); {CALLEE_MARK}")
    return lines
