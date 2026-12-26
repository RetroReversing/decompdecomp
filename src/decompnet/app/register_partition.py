"""Locals the target keeps in one register written as one local, all of them in one child.

A long function's author often used one variable for several short values: a neighbour, its target, the entry read near the
end. A candidate with a local for each gets other registers, because GCC 2.x's global.c hands registers out by priority and
merging lives changes every priority they touch. Merging only some of them is usually worse than none (an N64 kart game's
slot updater, KMC GCC 2.7.2: 470 with none, 490, 890 and 910 with parts, 310 with all), so no search that takes one merge
at a time gets there; and the C alone doesn't say which belong together.

The compiler does. One more compile with `-dp -dl -dg` gives each value's register, which values are never live together
(global.c's conflicts), and the instruction each assembly line came from. Paired with the judge's rows, that is the register
the target has for each value (`role_votes`). The compiler numbers the values of plain locals in the order they are declared,
which is how a value gets its name back (`names`). Locals of one type whose values the target holds in one register and that
are never live together are written as one; a local without a value of its own (combine folded it into its uses) is tried
with each group. No verdict comes from here: a child is judged like any other.

GCC 2.x for MIPS only: IDO writes no such dump, and its drafts name the target's register themselves (the repair library's
merge_disjoint_temporaries)."""
import collections
import dataclasses
import logging
import re
from difflib import SequenceMatcher
from pathlib import Path

from . import allocation_priority

FAMILY = 'locals_by_target_register'
FAMILIES = (FAMILY,)
LIMIT = 10  # children
SHARE = 0.75  # of a value's rows that must name one register
FLAGS = ('-dp', '-dl', '-dg')
NAMES = ['zero', 'at', 'v0', 'v1', 'a0', 'a1', 'a2', 'a3', 't0', 't1', 't2', 't3', 't4', 't5', 't6', 't7',
         's0', 's1', 's2', 's3', 's4', 's5', 's6', 's7', 't8', 't9', 'k0', 'k1', 'gp', 'sp', 'fp', 'ra']
FIRST_PSEUDO = 64
_MODES = {'s8': 'QI', 'u8': 'QI', 'char': 'QI', 's16': 'HI', 'u16': 'HI', 'short': 'HI', 's32': 'SI', 'u32': 'SI', 'int': 'SI',
          'long': 'SI', 'unsigned': 'SI', 'signed': 'SI', 'f32': 'SF', 'float': 'SF', 'f64': 'DF', 'double': 'DF', 's64': 'DI',
          'u64': 'DI'}
_LOCAL = re.compile(r'(?m)^[ \t]*(?P<type>(?:(?:unsigned|signed|const|volatile|struct|union|register)\s+)*[A-Za-z_]\w*(?:\s*\*)*)\s*'
                    r'\b(?P<name>[A-Za-z_]\w*)[ \t]*(?P<rest>\[[^;]*\]|=[^;]*|)[ \t]*;[ \t]*\n?')


# ---------------------------------------------------------------- the dumps

def _registers(text):
    out = []
    for token in re.findall(r'\$(\w+)', text):
        out.append(NAMES[int(token)] if token.isdigit() and int(token) < 32 else token)
    return out


def instruction_shape(instruction):
    """(opcode, registers) with the assembler's spellings of one instruction made the same."""
    opcode, _, operands = instruction.strip().partition(' ')
    registers = tuple(_registers(operands))
    if opcode == 'sll' and registers == ('zero', 'zero'):
        return 'nop', ()
    if opcode in ('beq', 'bne', 'beql', 'bnel') and len(registers) == 2 and 'zero' in registers:
        if registers[0] == registers[1]:
            return opcode, registers
        zero_branch = {'beq': 'beqz', 'bne': 'bnez', 'beql': 'beqzl', 'bnel': 'bnezl'}
        return zero_branch[opcode], tuple(reg for reg in registers if reg != 'zero')
    if opcode in ('addu', 'or') and len(registers) == 3 and 'zero' in registers[1:]:
        source = next((reg for reg in registers[1:] if reg != 'zero'), 'zero')
        return 'move', (registers[0], source)
    if opcode in ('addiu', 'ori') and len(registers) == 2 and registers[1] == 'zero':
        return 'li', registers[:1]
    return opcode, registers


def role_votes(asm, insns, disposition, rows, function=None):
    """{value: Counter of the target's registers} from the compiler's assembly (`-dp`: each line names its insn) aligned with
    the judge's rows."""
    if function:
        label = re.search(rf'^[ \t]*{re.escape(function)}:[ \t]*$', asm, re.M)
        if label:
            asm = asm[label.end():]
            end = re.search(rf'^[ \t]*\.end[ \t]+{re.escape(function)}(?:\s|$)', asm, re.M)
            if end:
                asm = asm[:end.start()]
    lines = []
    for line in asm.splitlines():
        match = re.match(r'\s+([a-z][a-z.0-9]*)\b\s*([^#]*)(?:#\s*(\d+)\s.*)?$', line)
        if match:
            lines.append((instruction_shape(f'{match[1]} {match[2]}'), int(match[3]) if match[3] else None))
    ours = [(instruction_shape(row[2]), row[1]) for row in rows if row[2]]
    matcher = SequenceMatcher(None, [shape for shape, _ in lines], [shape for shape, _ in ours], autojunk=False)
    votes = collections.defaultdict(collections.Counter)
    for left, right, size in matcher.get_matching_blocks():
        for offset in range(size):
            (opcode, candidate_regs), uid = lines[left + offset]
            target = ours[right + offset][1]
            if uid not in insns or not target:
                continue
            target_op, target_regs = instruction_shape(target)
            if opcode != target_op or len(candidate_regs) != len(target_regs):
                continue
            pseudos = {p for p in insns[uid] if p >= FIRST_PSEUDO and 0 <= disposition.get(p, -1) < len(NAMES)}
            for candidate_reg, target_reg in zip(candidate_regs, target_regs):
                owners = [p for p in pseudos if NAMES[disposition[p]] == candidate_reg]
                if len(owners) == 1 and target_reg in NAMES:
                    votes[owners[0]][target_reg] += 1
    return votes


def parse(lreg, greg):
    """({insn: [values it mentions]}, {value: register number}, {value: values live with it}, {value of a C variable: mode})."""
    insns = {}
    for block in re.split(r'\n(?=\()', lreg):
        if head := re.match(r'\((?:insn|jump_insn|call_insn) (\d+) ', block):
            insns[int(head[1])] = [int(r) for r in re.findall(r'\(reg(?:/\w+)*:\w+ (\d+)', block)]
    disposition = {}
    if ';; Register dispositions:' in greg:
        block = greg.split(';; Register dispositions:')[1].split('\n\n')[0]
        disposition = {int(p): int(h) for p, h in re.findall(r'(\d+) in (\d+)', block)}
    conflicts = {int(p): {int(x) for x in rest.split()} - {int(p)} for p, rest in re.findall(r'^;; (\d+) conflicts: ([^\n]*)', greg, re.M)}
    variables = {int(p): mode for mode, p in re.findall(r'\(reg(?:/\w+)*/v(?:/\w+)*:(\w+) (\d+)', lreg)}
    return insns, disposition, conflicts, {p: mode for p, mode in variables.items() if p >= FIRST_PSEUDO}


# ---------------------------------------------------------------- the source

def _mode(kind):
    if '*' in kind:
        return 'SI'
    words = [w for w in kind.split() if w not in ('const', 'volatile', 'register')]
    return next((_MODES[w] for w in reversed(words) if w in _MODES), None)


def declared(clean, span):
    """[(name, type, start, end, initialised)] of the scalars declared at the head of the function, in order."""
    opening = clean.find('{', *span)
    found, at = [], clean.find('\n', opening) + 1
    while opening >= 0 and at:
        while clean[at:at + 1] == '\n' or clean[at:clean.find('\n', at)].isspace():
            at = clean.find('\n', at) + 1
        hit = _LOCAL.match(clean, at, span[1])
        if not hit or hit['type'].split()[0] in ('return', 'goto', 'else', 'typedef', 'extern', 'static', 'case'):
            break
        at = hit.end()
        if hit['rest'].startswith('['):
            continue
        found.append((hit['name'], ' '.join(hit['type'].replace('*', ' * ').split()), hit.start(), hit.end(), bool(hit['rest'])))
    return found


def after_parameters(lreg, count):
    """The value of the first local, from the parameters' (one value each, in order): the first instructions copy the
    argument registers to them. None when none is copied so (a narrow one takes a second value)."""
    hits = re.findall(r'\(set \(reg(?:/\w+)*/v(?:/\w+)*:SI (\d+)\)\s*\(reg(?:/\w+)*:SI ([4-7]) \w+\)\)', lreg)
    firsts = {int(p) - (int(register) - 4) for p, register in hits if int(register) - 4 < count}
    return firsts.pop() + count if len(firsts) == 1 else None


def names(locals_, variables, first=None):
    """{value: local}. GCC 2.x makes the value of each plain local as it reads the declaration, so the numbers run on from the
    parameters' without a gap; a value the optimiser removed leaves its number unused. {} when the types don't settle where
    the locals begin (an initialiser takes numbers of its own) and `first` (after_parameters) doesn't say."""
    locals_ = list(locals_)
    if any(one[4] for one in locals_):
        locals_ = locals_[:next(i for i, one in enumerate(locals_) if one[4])]
    modes = [_mode(one[1]) for one in locals_]
    if not locals_ or not variables:
        return {}
    best = []
    for base in range(min(variables), max(variables) + 1):
        here = [(base + i, i) for i in range(len(locals_)) if base + i in variables]
        if here and all(modes[i] == variables[p] for p, i in here):
            best.append((len(here), base, here))
    best.sort(key=lambda one: (one[1] != first, -one[0]))
    if not best or best[0][1] != first and len(best) > 1 and best[0][0] == best[1][0]:
        return {}
    return {p: locals_[i][0] for p, i in best[0][2]}


def _mentions(clean, span, name):
    return [m.start() for m in re.finditer(rf'(?<![\w.])(?<!->){re.escape(name)}\b', clean[:span[1]]) if m.start() > span[0]]


def groups(locals_, named, votes, conflicts, disposition):
    """({register: [locals]}, [locals without a value of their own]): the first with two or more, never live together."""
    kinds = {one[0]: one[1] for one in locals_}
    order = {one[0]: i for i, one in enumerate(locals_)}
    roles = collections.defaultdict(list)
    for value, name in sorted(named.items()):
        counts = votes.get(value)
        if value not in conflicts or not counts:
            continue
        register, share = counts.most_common(1)[0]
        if share >= SHARE * sum(counts.values()):
            roles[register, kinds[name]].append((value, name))
    found = {}
    for key, members in roles.items():
        members.sort(key=lambda one: (-sum(votes[one[0]].values()), one[0]))
        kept = []
        for value, name in members:
            if all(value not in conflicts[other] and other not in conflicts[value] for other, _ in kept):
                kept.append((value, name))
        misplaced = any(NAMES[disposition[value]] != key[0] for value, _ in kept if 0 <= disposition.get(value, -1) < len(NAMES))
        found[key] = sorted((name for _, name in kept), key=order.get), misplaced
    held = set(named.values())
    loose = [one[0] for one in locals_ if one[0] not in held and not one[4]]
    return found, loose


def merged(source, clean, span, locals_, plan):
    """`source` with each group of `plan` written as its first local."""
    where = {one[0]: one for one in locals_}
    edits = []
    for group in plan:
        for name in group[1:]:
            _, _, start, end, _ = where[name]
            edits.append((start, end, ''))
            edits += [(at, at + len(name), group[0]) for at in _mentions(clean, span, name) if not start <= at < end]
    for start, end, text in sorted(edits, reverse=True):
        source = source[:start] + text + source[end:]
    return source


def children(source, name, rows, asm, lreg, greg):
    """[(family, child)] of a candidate, from its rows and its compiler's dumps."""
    from ..forks.csource import _blank, find
    span = find(source, name)
    if span is None:
        return []
    clean = _blank(source)
    locals_ = declared(clean, span)
    if len({one[0] for one in locals_}) != len(locals_):
        return []
    insns, disposition, conflicts, variables = parse(lreg, greg)
    parameters = [p for p in clean[clean.index('(', span[0]) + 1:clean.find('{', *span)].rpartition(')')[0].split(',') if p.strip() not in ('', 'void')]
    first = after_parameters(lreg, len(parameters)) if parameters else min(variables, default=None)
    named = names(locals_, variables, first)
    if not named:
        return []
    taken = {one[0] for one in locals_ if re.search(rf'&\s*{one[0]}\b(?!\s*(?:\[|->|\.))', clean[span[0]:span[1]])}
    named = {value: one for value, one in named.items() if one not in taken}
    found, loose = groups(locals_, named, role_votes(asm, insns, disposition, rows, name), conflicts, disposition)
    kinds = {one[0]: one[1] for one in locals_}
    ready = {key: members for key, (members, misplaced) in found.items() if len(members) > 1 and misplaced}

    def joined(key, members):
        """The group with the loose locals of its type: those whose uses hold no use of a member between them."""
        out = list(members)
        used = sorted(at for one in members for at in _mentions(clean, span, one))
        for one in loose:
            spots = [at for at in _mentions(clean, span, one) if at > locals_[-1][3]]
            if kinds[one] == key[1] and one not in taken and len(spots) > 1 and not any(spots[0] < at < spots[-1] for at in used):
                out.append(one)
        return out
    plans = []
    everything = list(ready.values())
    if len(everything) > 1:
        plans.append(everything)
    singles = {key: members for key, (members, misplaced) in found.items() if misplaced}
    for key, members in singles.items():
        whole = joined(key, members)
        if len(whole) > len(members):
            plans.append([whole, *(other for k, other in ready.items() if k != key)])
            plans.append([whole])
    plans += [[members] for members in everything]
    out = []
    for plan in plans:
        child = merged(source, clean, span, locals_, plan)
        if child != source and child not in out:
            out.append(child)
    return [(FAMILY, child) for child in out[:LIMIT]]


# ---------------------------------------------------------------- the project

def eligible(rows):
    """Whether the rows show registers in other places and little else: the same instructions in all but a few rows."""
    changed = [row for row in rows if row[0] != ' ']
    swapped = [row for row in changed if row[1] and row[2] and instruction_shape(row[1])[0] == instruction_shape(row[2])[0]
               and instruction_shape(row[1]) != instruction_shape(row[2])]
    return len(swapped) >= 2 and len(swapped) * 2 >= len(changed)


def covers(cmd):
    """Whether a compile command is GCC 2.x's own driver, or SN's (`--cc`), which hands its last flags to cc1."""
    return allocation_priority.enabled(cmd) or '--cc' in cmd


def dumps(invocation, header, source):
    """(assembly, lreg, greg) of one more compile with the dumps on, or None. SN's driver leaves its assembly beside the
    object; GCC's own is told to stop there."""
    from .. import compiler
    words = list(invocation.cmd)
    if not covers(words):
        return None
    driven = '--cc' in words
    words = [*words, *FLAGS] if driven else [words[0], *FLAGS, *('-S' if word == '-c' else word for word in words[1:])]
    probe = dataclasses.replace(invocation, cmd=words, identity=None)
    kinds = {'.s': '.s', '.lreg': '.lreg', '.greg': '.greg'} | ({} if driven else {'.o': '.s'})  # (`-S -o func.o`)
    seen = {}

    def sink(work):
        for path in Path(work).rglob('*'):
            if path.suffix in kinds and path.is_file():
                seen[kinds[path.suffix]] = path.read_text(errors='replace').replace('\r\n', '\n')
    with compiler.capture_artifacts(sink):
        compiler.compile_source(probe, header, source)  # (GCC's own gives no object, so its verdict says nothing)
    return (seen['.s'], seen['.lreg'], seen['.greg']) if len(seen) == 3 else None


def variants(source, name, header, profile, rows, arch='mips'):
    """[(family, child)] from the judge's `rows`; one compile, only when they show registers in other places."""
    from ..project import compiler_config
    if arch != 'mips' or not eligible(rows):
        return []
    try:
        found = dumps(compiler_config(Path('.'), {'compiler': profile}), header, source)
        return children(source, name, rows, *found) if found else []
    except Exception:  # noqa: BLE001 - one more lead: an odd dump ends no search
        logging.getLogger('decompdecomp').info('register partition failed for %s', name, exc_info=True)
        return []


def measured(net, proj, fn, source):
    """`variants` for a caller without the diff of `source`: made here, by the compile the judge keeps anyway."""
    from ..network import compiler_for
    try:
        profile = dict(compiler_for(net.cfg(proj), fn['vram'], fn))
        if proj['arch'] != 'mips' or not str(profile.get('toolchain') or '').startswith(('gcc-2', 'sn-n64')):
            return []
        if isinstance(profile.get('flags'), str):
            profile['flags'] = profile['flags'].split()
        header = (net._context(proj['id'], fn['unit']) or {'header': ''})['header']
        result = net._compile(proj, header, source, fn)
        candidate, verdict, _ = net._evaluate(fn, proj, result.obj) if result.ok else (None, None, None)
        rows = net._score_candidate(fn, proj, candidate, verdict).rows if candidate is not None else ()
    except Exception:  # noqa: BLE001
        logging.getLogger('decompdecomp').info('register partition had no diff for %s', fn['name'], exc_info=True)
        return []
    return variants(source, fn['name'], header, profile, rows, proj['arch'])
