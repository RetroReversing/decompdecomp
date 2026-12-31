"""Call signatures checked at claim: the calls in a saved best against the callees' matched C, the shared header and
the target's own call sites (the skill's signatures.py, printed by setup.py after a claim).

An m2c prototype is a guess from the registers live at a call: it passes `$a1` when `$a1` only still held a value
(docs/learnings/finding/stray-global-call-argument-reorders-cursor-sums.md: a display-list builder's last nine rows,
55 -> 0, were one stray argument the callee's matched source does not take). Weaker agents spent hours on the
spelling of the code around such a call; the fix was the call. This compares, for every call in the function's C:

- its argument count with the callee's matched definition (strong: the matched C compiles to the callee's bytes) and
  with the shared header's prototype, and the two of those with each other (return type too);
- with the target's call site (MIPS): the argument registers and outgoing stack words (`0x10($sp)` on) it sets before
  the `jal` (a lower bound of the arguments) and whether it reads `$v0` after it (the result used or not);
- the function's own parameters with what its matched callers pass and what its target reads before writing;
- a callee with no matched C with its own target code (`Arch.entry_arguments`): an argument register it reads before
  writing it is a parameter, so a call that passes fewer is missing one, even when this caller's target sets nothing
  at the `jal` (the value was already in the register: `Arch.call_argument_holders` names what left it there).

Each finding names the mismatch and, where supported, an edit. Argument count alone does not locate an extra argument. Pure but for `unmatched_listings`: the worker (hosted_judge `signatures`)
gathers the sources. A lead, not
a verdict: make the edit and judge it. MIPS target reading only (`jal`, `$a0`-`$a3`, `$v0`); other processors get
the C-only checks (prototype against matched definition and callers), and no verdict on a callee's own code until
their `arch/` module has the two readers."""
from __future__ import annotations

import json
import re

KEYWORDS = {'if', 'while', 'for', 'switch', 'return', 'sizeof', 'do', 'else', 'case', 'goto', 'defined'}
# A parameter list may hold one level of parentheses: a pointer to an array (`s8 (*box)[4]`) or a function pointer
# (`void (*cb)(s32)`). Without them a matched callee written that way had no prototype here, so a stray m2c argument
# to it went unreported (a 182-instruction loader stayed at 120 for hours on one extra `count`, 120 -> 0 dropped).
DECL = re.compile(r'(?:^|(?<=[;}\n]))[ \t]*((?:(?:extern|static|inline|const|volatile|unsigned|signed|struct|union|enum)'
                  r'\s+)*[A-Za-z_]\w*(?:[\s*]+))([A-Za-z_]\w*)\s*\(((?:[^()]|\([^()]*\))*)\)\s*(\{|;)', re.M)
CALL = re.compile(r'\b([A-Za-z_]\w*)\s*\(')
ARG_REGS = ('$a0', '$a1', '$a2', '$a3')
NO_WRITE = re.compile(r'^(?:s[bhwd][lr]?|swc1|sdc1|sc|scd|b\w*|j|jr|jalr?|mt\w*|dmtc1|ctc1|cache|sync|syscall|break|t\w+)$')
INSN = re.compile(r'^\s*(?:/\*.*?\*/\s*)?([a-z][\w.]*)\s*(.*)$')
LABEL = re.compile(r'^\s*(?:glabel\s+\S+|\.?L?\w+:)\s*$')
REG = re.compile(r'\$\w+')
MAX_FORWARD = 16


def _strip_comments(text):
    text = re.sub(r'/\*.*?\*/', lambda m: re.sub(r'[^\n]', ' ', m[0]), text, flags=re.S)
    return re.sub(r'//[^\n]*', '', text)


def _split_args(text):
    """The top-level arguments of an argument list's text."""
    if not text.strip():
        return []
    out, depth, start = [], 0, 0
    for i, ch in enumerate(text):
        if ch in '([{':
            depth += 1
        elif ch in ')]}':
            depth -= 1
        elif ch == ',' and depth == 0:
            out.append(text[start:i].strip())
            start = i + 1
    out.append(text[start:].strip())
    return out


def _params(text):
    """(count, varargs) of a parameter list (`void` and `` are none; an old-style `()` is unknown: None)."""
    text = text.strip()
    if text == 'void':
        return 0, False
    if not text:
        return None, False
    parts = _split_args(text)
    varargs = parts[-1] == '...'
    return len(parts) - varargs, varargs


_ALIAS = re.compile(r'\btypedef\s+((?:\w+\s+)*?\w+)\s+(\w+)\s*;')


def scalar_aliases(text):
    """{name: canonical scalar} of the plain typedefs in some C (`typedef u64 OSTime;`: u64)."""
    out = {}
    for spelled, name in _ALIAS.findall(text):
        kind = CANON.get(spelled) or out.get(spelled)
        if kind and name not in CANON:
            out[name] = kind
    return out


def _param_type(text, aliases):
    """The canonical scalar type of one parameter (`f32 x` and `float` are f32), or None for anything else."""
    if '*' in text or '[' in text or '(' in text:
        return None
    words = [w for w in text.split() if w not in ('const', 'volatile', 'register')]
    known = {**aliases, **CANON}
    return known.get(' '.join(words)) or known.get(' '.join(words[:-1]))


def split_argument(args, types):
    """(which parameter, the two word arguments) when the C passes the halves of one 64-bit parameter as two arguments
    (m2c, before it knew the prototype), or None. Every other argument must fit its parameter one to one."""
    wide = [i for i, kind in enumerate(types) if kind in ('s64', 'u64')]
    if len(wide) != 1 or len(args) != len(types) + 1:
        return None
    return wide[0], args[wide[0]:wide[0] + 2]


_WORD_READ = re.compile(r'(?P<base>\w+(?:(?:->|\.)\w+)*)\[(?P<index>\d+)\]|\*(?P<star>\w+)|'
                        r'M2C_FIELD\((?P<field>.+), \w+ \*, (?P<offset>0x[0-9A-Fa-f]+|\d+)\)')


def whole_value(kind, high, low):
    """One 64-bit read for two reads of neighbouring words (`p[0], p[1]` is `*(u64 *)p`), or '' when they aren't."""
    reads = []
    for text in (high, low):
        hit = _WORD_READ.fullmatch(text)
        if not hit:
            return ''
        if hit['field']:
            reads.append((hit['field'], int(hit['offset'], 0)))
        else:
            reads.append((hit['star'] or hit['base'], 4 * int(hit['index'] or 0)))
    (base, first), (other, second) = reads
    if base != other or second != first + 4:
        return ''
    return f'*({kind} *){base}' if not first else f'*({kind} *)((char *){base} + 0x{first:X})'


def prototypes(text):
    """{name: {'ret', 'params', 'varargs', 'defined', 'types', 'pointers'}} for every function declared or defined in C
    text. `types`: each parameter's scalar type, None for another; `pointers`: whether it is written as a pointer."""
    out = {}
    text = _strip_comments(text or '')
    aliases = scalar_aliases(text)
    for hit in DECL.finditer(text):
        ret, name = ' '.join(hit[1].replace('*', ' * ').split()).replace(' *', '*'), hit[2]
        if name in KEYWORDS or ret.split()[-1] in KEYWORDS | {'else'}:
            continue
        ret = ' '.join(w for w in ret.split() if w not in ('extern', 'static', 'inline'))
        count, varargs = _params(hit[3])
        entry = {'ret': ret, 'params': count, 'varargs': varargs, 'defined': hit[4] == '{',
                 'types': [_param_type(p, aliases) for p in _split_args(hit[3]) if p != '...'] if count else [],
                 'pointers': ['*' in p or '[' in p for p in _split_args(hit[3]) if p != '...'] if count else []}
        if name not in out or entry['defined']:
            out[name] = entry
    return out


_QUALIFIERS = {'const', 'register', 'extern', 'static', 'inline', '__inline', '__inline__'}
_TYPE_WORDS = {'unsigned', 'signed', 'struct', 'union', 'enum', 'long', 'short', 'volatile'}


def _written_type(param):
    """A parameter's type as written, without its name: `Pft *x` and `Pft *` are both `Pft *`."""
    words = [w for w in re.findall(r'\w+|\*|\[[^]]*\]|\S', param) if w not in _QUALIFIERS]
    arrays = ['*' for w in words if w.startswith('[')]
    words = [w for w in words if not w.startswith('[')]
    if len(words) > 1 and re.match(r'[A-Za-z_]', words[-1]) and words[-2] not in _TYPE_WORDS \
            and words[-1] not in ('int', 'char', 'float', 'double', *_TYPE_WORDS):
        words.pop()
    return ' '.join(words + arrays)


def conflicting(source, header):
    """The functions `source` declares with other types than `header` does, sorted: an error in C, an overload in C++.
    Types are compared as written, so a typedef's two names count as a difference; an empty parameter list only
    disagrees by what it returns."""
    def written(text):
        out = {}
        for hit in DECL.finditer(_strip_comments(text or '')):
            ret = [w for w in re.findall(r'\w+|\*', hit[1]) if w not in _QUALIFIERS]
            if hit[2] not in KEYWORDS and ret and ret[-1] not in KEYWORDS | {'else'}:
                params = [_written_type(p) for p in _split_args(hit[3])] if hit[3].strip() else None
                out[hit[2]] = ' '.join(ret), params
        return out
    mine, theirs = written(source), written(header)
    return sorted(name for name, (ret, params) in mine.items() if name in theirs
                  and (ret != theirs[name][0] or None not in (params, theirs[name][1]) and params != theirs[name][1]))


def _close(text, open_at):
    depth = 0
    for i in range(open_at, len(text)):
        if text[i] == '(':
            depth += 1
        elif text[i] == ')':
            depth -= 1
            if depth == 0:
                return i
    return -1


def body(source, name):
    """The text of `name`'s definition in source (comments blanked), or ''."""
    text = _strip_comments(source or '')
    for hit in DECL.finditer(text):
        if hit[2] == name and hit[4] == '{':
            depth = 0
            for i in range(hit.end() - 1, len(text)):
                depth += text[i] == '{'
                depth -= text[i] == '}'
                if depth == 0:
                    return text[hit.start():i + 1]
    return ''


def calls(text, known=None):
    """[{'callee', 'args' [text], 'used', 'line'}] for the calls in a function's text (after its own header); `known`
    (names) limits it to those callees."""
    out = []
    start = text.find('{')
    for hit in CALL.finditer(text, max(start, 0)):
        name = hit[1]
        if name in KEYWORDS or (known is not None and name not in known):
            continue
        before = text[:hit.start()].rstrip()
        if before.endswith(('.', '->')):
            continue
        end = _close(text, hit.end() - 1)
        if end < 0:
            continue
        lead = re.split(r'[;{}]|\belse\b|\bdo\b|\w:(?!:)', before)[-1].strip()
        if lead in ('', '(void)'):
            used = lead == '' and not text[end + 1:].lstrip().startswith(';')  # `f();` or `(void)f();`: unused
        else:
            used = True  # `x = f()`, `return f()`, `if (f())`, `g(f())`
        out.append({'callee': name, 'args': _split_args(text[hit.end():end]), 'used': used,
                    'line': text[:hit.start()].count('\n') + 1})
    return out


def _insns(asm):
    """[(mnemonic, [operands], label_before)] of a target's assembly text."""
    out, label = [], True
    for line in (asm or '').splitlines():
        if LABEL.match(line) or line.strip().startswith(('glabel', 'endlabel', '.')) and line.strip().endswith(':'):
            label = True
            continue
        hit = INSN.match(line)
        if not hit or hit[1] in ('glabel', 'endlabel', 'nonmatching') or line.strip().startswith(('.', '#')):
            if line.strip().endswith(':'):
                label = True
            continue
        ops = [o.strip() for o in hit[2].split(',')] if hit[2].strip() else []
        out.append((hit[1], ops, label))
        label = False
    return out


def _writes(mnemonic, ops):
    if NO_WRITE.match(mnemonic) or not ops:
        return set()
    return set(REG.findall(ops[0]))


def _reads(mnemonic, ops):
    regs = set()
    for i, op in enumerate(ops):
        if i == 0 and not NO_WRITE.match(mnemonic) and '(' not in op:
            continue
        regs |= set(REG.findall(op))
    return regs


def _jumps(mnemonic):
    return mnemonic.startswith(('b', 'j')) and mnemonic != 'break'


def call_sites(asm, aliases=None):
    """[{'callee', 'arg_regs' (highest $aN set before the jal, +1), 'set_args' (the argument positions set there: the $aN, and
    the outgoing stack words from `0x10($sp)` as 4 on),
    'result' (True read, False overwritten unread, None unknown), 'low_result' (whether $v1 is read before anything writes it:
    the low word of a 64-bit result)}] for each `jal` of a MIPS target. `aliases` maps the
    assembly's labels to function names."""
    aliases = aliases or {}
    insns = _insns(asm)
    out = []
    # a store that is loaded back from its slot saves a register: no argument of the first call it happens to precede
    saves = {tuple(o) for m, o, _ in insns if m == 'lw' and len(o) == 2 and re.fullmatch(r'\$(?:s\d|ra|fp)', o[0])}
    for i, (mnemonic, ops, _) in enumerate(insns):
        if mnemonic != 'jal' or not ops:
            continue
        written, stacked = set(), set()
        window = [insns[i + 1][:2]] if i + 1 < len(insns) else []  # before the call, the delay slot last
        if i + 1 < len(insns):
            written |= _writes(*insns[i + 1][:2])  # the delay slot
            stacked |= set() if tuple(insns[i + 1][1]) in saves else _stack_arguments(*insns[i + 1][:2])
        for j in range(i - 1, -1, -1):
            m, o, label = insns[j]
            if _jumps(m) or (j > 0 and _jumps(insns[j - 1][0])):  # a branch, or the delay slot of one
                break
            written |= _writes(m, o)
            stacked |= set() if tuple(o) in saves else _stack_arguments(m, o)
            window.insert(0, (m, o))
            if label:
                break
        unread, spent = _argument_uses(written & set(ARG_REGS), window)
        if insns[i][2]:  # a branch lands on the call itself: the other way in may set the registers differently
            unread = set()
        arg_regs = max((ARG_REGS.index(r) + 1 for r in written if r in ARG_REGS), default=0)
        result = None
        window = insns[i + 2:i + 2 + MAX_FORWARD]
        for k, (m, o, _label) in enumerate(window):
            if '$v0' in _reads(m, o):
                result = True
                break
            if m in ('jal', 'jalr'):
                # The next call's delay slot runs before that call returns: a collision walk's
                # `jal start; ...; jal end; move $s0, $v0` keeps the first result there, and calling it
                # "overwritten unread" sent agents to turn a used result into a bare statement.
                slot = window[k + 1] if k + 1 < len(window) else None
                result = bool(slot and '$v0' in _reads(*slot[:2]))
                break
            if '$v0' in _writes(m, o):
                result = False
                break
            if m == 'jr':
                break  # `return f();` or a void tail: the caller's own return type decides, not this site
            if m.startswith('b') or m == 'j':
                break
        low = False
        for k, (m, o, _label) in enumerate(window):
            low = '$v1' in _reads(m, o) or m in ('jal', 'jalr') and k + 1 < len(window) and '$v1' in _reads(*window[k + 1][:2])
            if low or _jumps(m) or '$v1' in _writes(m, o):
                break
        out.append({'callee': aliases.get(ops[0], ops[0]), 'arg_regs': arg_regs, 'result': result, 'low_result': low,
                    'set_args': sorted({ARG_REGS.index(r) for r in written if r in ARG_REGS} | stacked),
                    'unread_args': sorted(ARG_REGS.index(r) for r in unread),
                    'spent_args': sorted(ARG_REGS.index(r) for r in spent)})
    return out


ARITHMETIC = re.compile(r'^(?:and|or|xor|nor|addu|subu|slt|sltu|sllv|srlv|srav|mult|multu|div|divu)i?u?$')


def _one_register(kind, scalars):
    """Whether a parameter of this type takes one general register, so that position and register number agree."""
    word = scalars.get(kind, kind)
    return bool(word) and (word.endswith('*') or bool(re.fullmatch(r'[su](?:8|16|32)|(?:(?:un)?signed )?(?:char|short|int|long)', word)))


def _argument_uses(registers, window):
    """Of the argument registers a call's block writes: (those nothing reads before the call, those that only feed the
    computing of another register). No compiler writes a register for nothing, so the first are arguments; the second may
    be a constant the block needed (`lui $a3; ori $a3; ... and $a1, $a1, $a3`), not a fourth argument."""
    unread, spent = set(), set()
    for register in registers:
        last = max((k for k, one in enumerate(window) if register in _writes(*one)), default=None)
        if last is None:
            continue
        readers = [one for one in window[last + 1:] if register in _reads(*one)]
        if not readers:
            unread.add(register)
        elif all(ARITHMETIC.match(m) and register not in _writes(m, o) for m, o in readers):
            spent.add(register)
    return unread, spent


STACK_STORE = re.compile(r'^(?:sw|sh|sb|swc1)$')
STACK_SLOT = re.compile(r'^(-?(?:0x[0-9A-Fa-f]+|\d+))\(\$sp\)$')


def _stack_arguments(mnemonic, ops):
    """The argument positions from 4 on that a store to the outgoing area sets (o32: the fifth argument at `0x10($sp)`,
    the sixth at `0x14($sp)`): a loader's `sw $v0, 0x10($sp)` before `jal` was advised away as m2c's guess because only
    `$a0`-`$a3` were read, and the exact caller passes it."""
    if not STACK_STORE.match(mnemonic) or len(ops) < 2:
        return set()
    hit = STACK_SLOT.match(ops[1].replace(' ', ''))
    if not hit:
        return set()
    offset = int(hit[1], 0)
    return {4 + (offset - 0x10) // 4} if offset >= 0x10 else set()


def _spent_text(params, n, spent):
    fed = [_argument_place(p) for p in range(params, n) if p in spent]
    return f" {', '.join(fed)} only fed the computing of another argument: drop it." if fed else ''


def _argument_place(position):
    return ARG_REGS[position] if position < len(ARG_REGS) else f'0x{0x10 + 4 * (position - len(ARG_REGS)):X}($sp)'


def entry_params(asm):
    """How many of $a0-$a3 the target reads before writing them: a lower bound of its own parameters (MIPS)."""
    seen, written = 0, set()
    for mnemonic, ops, _ in _insns(asm):
        for r in _reads(mnemonic, ops):
            if r in ARG_REGS and r not in written:
                seen = max(seen, ARG_REGS.index(r) + 1)
        written |= _writes(mnemonic, ops)
        if mnemonic in ('jal', 'jalr'):
            break
    return seen


WIDTHS = {'s8': ('char', 'signed char', 's8'), 'u8': ('unsigned char', 'u8'), 's16': ('short', 'signed short', 's16'),
          'u16': ('unsigned short', 'u16'), 's32': ('int', 'signed int', 'signed', 'long', 's32'),
          'u32': ('unsigned', 'unsigned int', 'unsigned long', 'u32'), 'f32': ('float', 'f32'), 'f64': ('double', 'f64'),
          's64': ('long long', 'signed long long', 'long long int', 's64'),
          'u64': ('unsigned long long', 'unsigned long long int', 'u64')}
CANON = {name: canon for canon, names in WIDTHS.items() for name in names}


def return_differs(declared, defined):
    """Whether two return types make callers' code differ: a narrow (8/16-bit) or float type against another type.
    `s32`/`u32`/pointers are one width on MIPS (no extend after the call) and `void` against a value is the call sites'
    business (result-unused / void-result-read / void-result-used), so neither counts; unknown spellings (M2C_UNK, a struct) do not."""
    a, b = (CANON.get(' '.join(w for w in t.split() if w not in ('const', 'volatile'))) for t in (declared, defined))
    if not a or not b or a == b:
        return False
    return not ({a, b} <= {'s32', 'u32'} or {a, b} <= {'s64', 'u64'})


def _arg_list(args):
    return ', '.join(args) or 'void'


def registers_read(asm):
    """How many of $a0-$a3 a leaf function reads anywhere in its code (its highest, +1), or None when that can't bound its
    parameters: it calls or jumps out (a later callee may take them untouched), or it has no instructions to read."""
    insns = _insns(asm)
    if not insns or any(m in ('jal', 'jalr', 'j') or m == 'jr' and ops != ['$ra'] for m, ops, _ in insns):
        return None
    read = [ARG_REGS.index(r) + 1 for m, ops, _ in insns for r in _reads(m, ops) if r in ARG_REGS]
    return max(read, default=0)


# a split's own name for a function: by address, and in an overlay by its segment too (`func_8016DF24_code_8015C000`)
STALE = re.compile(r'func_([0-9A-Fa-f]{8})(?:_(code_\w+))?')


def stale_names(names):
    """{address: {segment or None: name}} of the names that are a split's own."""
    out = {}
    for name in names:
        if m := STALE.fullmatch(name):
            out.setdefault(int(m[1], 16), {})[m[2]] = name
    return out


def stale_name(stale, row):
    """The split's name among `stale_names` for the function in `row` (vram, unit), or None. A name with a segment is
    only that segment's: overlays share addresses."""
    at = stale.get(row['vram'], {})
    return at.get(row['unit']) or at.get(None)


def unmatched_listings(store, proj, names, matched):
    """{callee: its target assembly} for the called names that have no matched C here (`matched`: the names that
    do), read from the project's functions. A call by the address name a function had before a rename
    (`func_80012345`) finds it by address, as the matched lookup does."""
    names = [n for n in names if n not in matched]
    if not names:
        return {}
    stale = stale_names(names)
    rows = store.all(
        "SELECT name, vram, unit, asm FROM functions WHERE project_id=? AND asm IS NOT NULL AND gone_mark IS NULL AND (name IN (SELECT value "
        "FROM json_each(?)) OR vram IN (SELECT value FROM json_each(?)))", proj['id'], json.dumps(names),
        json.dumps(sorted(stale)))
    out, twice = {}, set()
    for row in rows:
        key = row['name'] if row['name'] in names else stale_name(stale, row)
        if key in out:
            twice.add(key)  # two functions answer to the name: neither listing is known to be the callee's
        elif key and row['asm']:
            out[key] = row['asm']
    return {key: asm for key, asm in out.items() if key not in twice}


def unpassed_arguments(name, source, header='', callee_sources=None, asm='', aliases=None, callee_asm=None,
                       processor=None):
    """The calls that pass fewer arguments than their callee's own code reads, for callees without matched C:
    [{'callee', 'line', 'index' (which of the function's calls of that callee), 'passed', 'reads' (the count the
    callee's entry proves), 'registers' (the ones read past what is passed), 'evidence' (the callee's reading
    instruction per register), 'held' ({register: {'instruction', 'ctype'}}: what this caller's target left there
    before the paired `jal`)}]. `callee_asm` is {callee: its target assembly}; `processor` is the project's Arch,
    and one without `entry_arguments` gives nothing (no verdict, not agreement)."""
    reader = getattr(processor, 'entry_arguments', None)
    own = body(source, name)
    if not reader or not own or not callee_asm:
        return []
    matched = {callee for callee, text in (callee_sources or {}).items()
               if (prototypes(text).get(callee) or {}).get('defined')}
    declarations = (prototypes(source), prototypes(header))

    def says(callee, key):
        return any(found.get(callee, {}).get(key) for found in declarations)
    holder = getattr(processor, 'call_argument_holders', None)
    sites = [dict(site, callee=(aliases or {}).get(site['callee'], site['callee']))
             for site in (holder(asm) if holder and asm else [])]
    out = []
    listed = [c for c in calls(own) if c['callee'] in callee_asm and c['callee'] not in matched
              and c['callee'] != name and not says(c['callee'], 'varargs') and not says(c['callee'], 'defined')]
    for callee in dict.fromkeys(c['callee'] for c in listed):
        entry = reader(callee_asm[callee]) or {}
        mine = [c for c in listed if c['callee'] == callee]
        theirs = [s for s in sites if s['callee'] == callee]
        for index, call in enumerate(mine):
            passed = len(call['args'])
            if entry.get('count', 0) <= passed:
                continue
            # the float pair shares positions with $a0/$a1, so a register is missing when its position is
            position = {'$a0': 0, '$a1': 1, '$a2': 2, '$a3': 3, '$f12': 0, '$f14': 1}
            registers = [r for r in entry['registers'] if position.get(r, -1) >= passed]
            held = theirs[index]['held'] if len(mine) == len(theirs) else {}
            out.append({'callee': callee, 'line': call['line'], 'index': index, 'passed': passed,
                        'args': call['args'], 'reads': entry['count'], 'registers': registers,
                        'evidence': {r: entry['evidence'][r] for r in registers},
                        'held': {r: held[r] for r in registers if r in held}})
    return out


def _unpassed_text(found):
    position = {'$a0': 0, '$a1': 1, '$a2': 2, '$a3': 3, '$f12': 0, '$f14': 1}
    callee = found['callee']
    parts = [f"line {found['line']}: {callee}({_arg_list(found['args'])}) passes {found['passed']}, and {callee} has "
             f"no matched C, but its own target code decides it:"]
    parts.append('; '.join(f"callee reads {r}: missing argument {position[r] + 1} (`{found['evidence'][r]}` before "
                           f"anything writes {r})" for r in found['registers']) + '.')
    for register, value in found['held'].items():
        kind = f" (a `{value['ctype']}` value)" if value.get('ctype') else ''
        parts.append(f"This caller's target leaves {register} = `{value['instruction']}`{kind} on the straight "
                     f"line into the call: pass the C value computed there (when nothing sets {register} at the "
                     f"`jal` itself, the compiler had already given that value the argument's register).")
    if not found['held']:
        parts.append("Add the argument to the call and the prototype (the value the target holds in that register "
                     "at the call).")
    return ' '.join(parts)


def check(name, source, header='', callee_sources=None, caller_sources=None, asm='', aliases=None, mips=True,
          callee_asm=None, processor=None):
    """The findings: [{'kind', 'callee', 'line', 'text'}] with the edit each suggests. `callee_asm` ({callee: target
    assembly} of the callees without matched C) and `processor` (the project's Arch) add the callee-reads check."""
    own = body(source, name)
    if not own:
        return [{'kind': 'none', 'callee': name, 'line': 0, 'text': f'{name} is not defined in this source.'}]
    header_protos = prototypes(header)
    source_protos = prototypes(source)
    matched = {}
    scalars = scalar_aliases('\n'.join([header, source, *(callee_sources or {}).values()]))
    for callee, text in (callee_sources or {}).items():
        entry = prototypes(text).get(callee)
        if entry and entry['defined']:
            matched[callee] = entry
    known = set(header_protos) | set(source_protos) | set(matched)
    known.discard(name)
    found = []

    def add(kind, callee, line, text):
        found.append({'kind': kind, 'callee': callee, 'line': line, 'text': text})
    c_calls = calls(own, known)
    sites = call_sites(asm, aliases) if mips and asm else []
    unpassed = unpassed_arguments(name, source, header, callee_sources, asm, aliases, callee_asm, processor)
    for entry in unpassed:
        found.append({'kind': 'callee-reads-argument', 'callee': entry['callee'], 'line': entry['line'],
                      'text': _unpassed_text(entry), 'registers': entry['registers'], 'held': entry['held']})
    told = {(entry['callee'], entry['line']) for entry in unpassed}  # the weaker call-site hint adds nothing there
    loaded = {}  # id(call) -> the argument positions the target sets for it
    every_site = {}  # id(call) -> those that every site it may be sets
    temporaries, only_passed = {}, {}  # id(call) -> positions that only fed another, and that nothing but the call reads
    target_results = {}  # id(call) -> result evidence from a paired machine call
    for callee in {c['callee'] for c in c_calls}:
        mine = [c for c in c_calls if c['callee'] == callee]
        theirs = [s for s in sites if s['callee'] == callee]
        for index, call in enumerate(mine):
            # without a one-to-one pairing, any of the callee's sites setting the register is reason to look
            if len(mine) == len(theirs):
                target_results[id(call)] = theirs[index]['result']
                paired = [theirs[index]]
            else:
                paired = theirs
            loaded[id(call)] = {position for site in paired for position in site['set_args']}
            temporaries[id(call)] = {position for site in paired for position in site['spent_args']}
            every_site[id(call)] = set.intersection(*(set(site['set_args']) for site in paired)) if paired else set()
            only_passed[id(call)] = set.intersection(*(set(site['unread_args']) for site in paired)) if paired else set()
    unread = set()
    for call in c_calls:
        callee, n = call['callee'], len(call['args'])
        where = f"line {call['line']}: {callee}({_arg_list(call['args'])})"
        definition = matched.get(callee)
        if mips and not definition and callee in (callee_asm or {}) and (call['line'], callee) not in unread:
            declared = header_protos.get(callee) or source_protos.get(callee) or {}
            needed = registers_read(callee_asm[callee])
            if needed is not None and needed < min(n, len(ARG_REGS)) and not declared.get('varargs') \
                    and not {'f32', 'f64'} & set(declared.get('types') or ()):
                unread.add((call['line'], callee))
                add('unread-argument', callee, call['line'],
                    f"{where} passes {n}, and {callee} has no matched C, but it calls nothing and its code reads "
                    + (f"no argument register past {ARG_REGS[needed - 1]}" if needed else "no argument register")
                    + f": try {needed} argument{'s' if needed != 1 else ''} in the call and the prototype (an m2c guess "
                    "from a register that only still held a value). Where the target keeps a register copy that then "
                    "goes, try `-g3` on an IDO function too.")
        if definition and definition['params'] is not None and not definition['varargs'] and n != definition['params']:
            split = split_argument(call['args'], definition['types']) if mips else None
            if split:
                # `f(p, w[0], w[1])` against `f(void *, u64)`: dropping the "extra" word puts the other in $a1
                kind = definition['types'][split[0]]
                whole = whole_value(kind, *split[1])
                add('split-64bit-argument', callee, call['line'],
                    f"{where} passes {n} arguments; {callee}'s matched C takes {definition['params']}, and its argument "
                    f"{split[0] + 1} is one `{kind}` (two argument words): `{split[1][0]}` and `{split[1][1]}` are its halves. "
                    + (f"Pass `{whole}`" if whole else f"Pass the one `{kind}` value they come from")
                    + ", and declare the prototype.")
            elif n > definition['params']:
                kept = [_argument_place(p) for p in range(definition['params'], n)
                        if p in loaded[id(call)] and p not in temporaries[id(call)]]
                if kept:
                    # Preserve the target's register evidence without assuming the source positions align.
                    add('extra-argument-loaded', callee, call['line'],
                        f"{where} passes {n} argument{'s' if n != 1 else ''}; {callee}'s matched C takes "
                        f"{definition['params']}, but the target sets {', '.join(kept)} just before the call. "
                        "Those register positions do not identify which source argument is extra. Compare the "
                        "matched parameter types with the caller's integer and floating-point argument registers "
                        "before removing or retaining a source argument."
                        + _spent_text(definition['params'], n, temporaries[id(call)]))
                else:
                    # A live FP value can be guessed as a leading argument before genuine pointer arguments.
                    # Truncation discards a real trailing pointer (Brush report 1798686096-0570).
                    advice = (f"drop {', '.join(f'`{a}`' for a in call['args'])} from the call and the prototype"
                              if definition['params'] == 0 else
                              "argument count alone does not identify which source argument is extra. Compare the "
                              "matched parameter types with the caller's integer and floating-point argument registers; "
                              "an incidental leading floating-point value can precede real pointer arguments. "
                              "Do not assume the trailing argument should be dropped")
                    add('extra-argument', callee, call['line'],
                        f"{where} passes {n} argument{'s' if n != 1 else ''}; {callee}'s matched C takes "
                        f"{definition['params']}: {advice}.")
            else:
                add('missing-argument', callee, call['line'],
                    f"{where} passes {n}; {callee}'s matched C takes {definition['params']}: add the missing "
                    f"argument{'s' if definition['params'] - n != 1 else ''} (the target sets them before the call).")
        elif definition and definition['params'] == n and not definition['varargs'] \
                and (past := [p for p in sorted(only_passed.get(id(call), ())) if p >= n]) \
                and all(pointer or _one_register(kind, scalars)
                        for kind, pointer in zip(definition['types'], definition['pointers'])):
            them = 'it' if len(past) == 1 else 'them'
            add('forwarded-argument', callee, call['line'],
                f"{where} passes {n}, as {callee}'s matched C takes, but the target sets "
                f"{', '.join(map(_argument_place, past))} for this call and nothing else reads {them}: {callee} may hand "
                f"{them} on (its own C then lacks the parameter). Pass {them}, with {callee} declared with `()` or the "
                f"extra parameter{'s' if len(past) != 1 else ''} for this caller.")
        if definition and definition['params'] == n and n >= len(ARG_REGS) and not definition['varargs'] \
                and n in every_site.get(id(call), ()) \
                and all(pointer or _one_register(kind, scalars)
                        for kind, pointer in zip(definition['types'], definition['pointers'])):
            # (a parameter the callee never reads leaves no trace in its own code)
            add('stack-argument', callee, call['line'],
                f"{where} passes {n}, as {callee}'s matched C takes, but the target also stores to "
                f"{_argument_place(n)} for this call: it passes at least {n + 1} (the callee may not read it). Add the "
                f"value stored there, with {callee} declared with `()` or the extra parameter for this caller.")
        if definition and definition['ret'] == 'void' and call['used']:
            result = target_results.get(id(call))
            if result is True:
                add('void-result-read', callee, call['line'],
                    f"{where}: the target reads $v0 after the call, but {callee}'s matched C returns void. "
                    f"Keep the result and verify the callee's return type against its machine code.")
            else:
                add('void-result-used', callee, call['line'],
                    f"{where}: the C uses the result of {callee}, whose matched C returns void. "
                    f"Verify the target call site and callee return path before changing the caller.")
    for callee, definition in matched.items():
        declared = header_protos.get(callee) or (source_protos.get(callee) if not source_protos.get(callee, {}).get(
            'defined') else None)
        if not declared:
            continue
        if (declared['params'] is not None and definition['params'] is not None
                and declared['params'] != definition['params']):
            add('prototype', callee, 0, f"the prototype of {callee} declares {declared['params']} parameter"
                f"{'s' if declared['params'] != 1 else ''}; its matched C takes {definition['params']}: fix the "
                f"prototype in the header (every caller is compiled against it).")
        else:
            # Declared as words, the matched floats are moved as integers: 0 is `move $a1, $zero` where the target has
            # `mtc1 $zero, $f0; mfc1 $a1, $f0`. Named only when this target has that move, because callers are exact with
            # either spelling when the value never was in a float register (121 of 2,400 exact functions declare another).
            floats = [i for i, (a, b) in enumerate(zip(declared['types'], definition['types'])) if a in ('s32', 'u32') and b == 'f32'
                      and i < len(ARG_REGS) and re.search(rf'\bmfc1\s+\{ARG_REGS[i]}\b', asm if mips else '')]
            if floats:
                add('parameter-type', callee, 0, f"the prototype of {callee} declares " + ', '.join(
                    f"argument {i + 1} `{declared['types'][i]}` where its matched C has `f32`" for i in floats)
                    + f", and the target moves a float into {', '.join(ARG_REGS[i] for i in floats)} (`mfc1`): declare `f32` and "
                    f"pass float values (`0.0f` for 0).")
        if return_differs(declared['ret'], definition['ret']):
            add('return-type', callee, 0, f"the prototype of {callee} returns `{declared['ret']}`; its matched C "
                f"returns `{definition['ret']}`: a width or signedness the callers' code depends on (an extend or "
                f"mask after the call). Declare `{definition['ret']}`.")
    if mips and asm:
        for callee in {c['callee'] for c in c_calls}:
            mine = [c for c in c_calls if c['callee'] == callee]
            theirs = [s for s in sites if s['callee'] == callee]
            if len(mine) != len(theirs):
                continue  # inlined, duplicated or reordered calls: no pairing
            # A float result comes back in $f0, so whether the target reads $v0 after the call says nothing about
            # it: a ray test's six `func_X(n, ...)` dot products (f32) were each reported "overwritten unread".
            ret = (matched.get(callee) or header_protos.get(callee) or source_protos.get(callee) or {}).get('ret')
            float_result = CANON.get(' '.join(w for w in (ret or '').split() if w not in ('const', 'volatile'))) in (
                'f32', 'f64')
            wide_result = {**scalars, **CANON}.get(' '.join(w for w in (ret or '').split() if w not in ('const', 'volatile'))) in (
                's64', 'u64')
            for call, site in zip(mine, theirs):
                n = len(call['args'])
                where = f"line {call['line']}: {callee}({_arg_list(call['args'])})"
                definition = matched.get(callee)
                if float_result:
                    site = dict(site, result=None)
                elif wide_result and site['low_result']:
                    site = dict(site, result=True)  # (a 64-bit result's low word is $v1: `(s32)osGetTime()` reads only that)
                if site['arg_regs'] > n and not definition and n < 4 and (callee, call['line']) not in told:
                    add('target-argument', callee, call['line'],
                        f"{where} passes {n}; the target sets {ARG_REGS[site['arg_regs'] - 1]} just before the call: "
                        f"it may take {site['arg_regs']} (add the value the target puts there).")
                if site['result'] is True and not call['used'] and (not definition or definition['ret'] != 'void'):
                    add('result-unused', callee, call['line'],
                        f"{where}: the target reads $v0 after the call but the C ignores the result: assign or use it.")
                if site['result'] is False and call['used'] and (not definition or definition['ret'] != 'void'):
                    add('result-unread', callee, call['line'],
                        f"{where}: the C uses the result but the target overwrites $v0 unread: call it as a "
                        f"statement (and declare it void if no caller reads it).")
    definition = source_protos.get(name) or {}
    mine = definition.get('params')
    passed = {}
    for caller, text in (caller_sources or {}).items():
        for call in calls(body(text, caller) or text, {name}):
            passed.setdefault(len(call['args']), []).append(caller)
    if mine is not None and passed and mine not in passed:
        counts = ', '.join(f"{n} ({', '.join(sorted(set(c))[:3])})" for n, c in sorted(passed.items()))
        add('own-prototype', name, 0, f"{name} takes {mine} parameter{'s' if mine != 1 else ''} but its matched "
            f"callers pass {counts}: give it the callers' parameter list.")
    if mips and asm and mine is not None and not definition.get('varargs'):
        reads = entry_params(asm)
        if reads > mine:
            add('own-prototype', name, 0, f"{name} takes {mine} parameter{'s' if mine != 1 else ''} but the target "
                f"reads {ARG_REGS[reads - 1]} before writing it: it takes at least {reads}.")
    return found


def render(findings):
    if not findings:
        return ['Call signatures: every call agrees with its callee\'s matched C, the header and the target\'s call '
                'sites; the function\'s own parameters agree with its callers.']
    if findings[0]['kind'] == 'none':
        return [findings[0]['text']]
    return ['Call signatures (fix these before any spelling search; each is a lead, judge it):'] + [
        f"- [{f['kind']}] {f['text']}" for f in findings]
