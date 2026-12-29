"""The arguments a MIPS function reads at its entry, and the values a caller already holds in an argument register
at a call (the `Arch.entry_arguments` and `Arch.call_argument_holders` readers; app/call_signatures.py).

O32 passes the first four words in $a0-$a3 (a leading float or double in $f12, a second in $f14). An argument
register that a function reads before it writes it is a parameter, whatever the function's C says, and that holds
for a function with no C at all: a caller drafted as `callee()` whose callee's own code starts with
`andi $v0, $a0, 0xFFFF` is missing an argument, even when the caller's target shows no set-up for it at the `jal`
(the value was already in $a0: a `u16` zero-extended for a compare a few rows earlier, 615 -> 0 by passing it).

`read(asm)` walks one path from the entry, the one every call takes first:
- a conditional branch is followed on its fall-through side (its delay slot runs either way; a branch-likely's only
  when taken, so it is skipped), since compiled code never branches on a condition that cannot fail;
- a call, a return or an unconditional jump ends the walk after its delay slot: a call clobbers the argument
  registers, and the code after a jump is another path;
- labels do not end it: the entry path falls through them with what it has read and written so far.
A register written on that path before it is read is not reported (`move $a0, $s0` first: a scratch use).

A store of $aN to the stack is a read (the prologue homing a parameter it needs after a call), unless the function
homes both $a2 and $a3: a varargs function homes the registers after its named parameters up to $a3 whether or not
it was passed them (`printf(fmt, ...)` stores $a1-$a3), so then no home store counts, only the other reads, and a
function that really homes its third and fourth parameters gets a lower bound, not a wrong report.

`holders(asm)` gives, for each `jal`, the instruction that last wrote each argument register on the straight line
into the call: back over conditional branches (reached only by falling through, while no label intervenes), up to a
label, an unconditional jump or the call before. That names the candidate for a missing argument.

Text in, plain data out; a lower bound and a lead, never a proof. Other processors have no reader (ROADMAP)."""
import re

from .mips_callsites import _CALLS, _STORES, effects, parse

INT_ARGS = ('a0', 'a1', 'a2', 'a3')
FLOAT_ARGS = ('fa0', 'fa1')  # $f12 and $f14, as mips_callsites names them
_LIKELY = frozenset({'beql', 'bnel', 'beqzl', 'bnezl', 'blezl', 'bgtzl', 'bltzl', 'bgezl', 'bc1tl', 'bc1fl'})
_LINKS = _CALLS | {'bltzal', 'bgezal'}
_UNCONDITIONAL = frozenset({'b', 'j', 'jr'})
_COMMENT = re.compile(r'/\*.*?\*/\s*')
_SP_SLOT = re.compile(r'\(\s*\$sp\s*\)\s*$')
_REG = re.compile(r'\$(\w+)')
WINDOW = 64  # instructions of the entry path read
BACK = 48  # instructions read back from a call
# what a setter says about the C type of the value it leaves: a load's width, or a mask
_LOADS = {'lbu': 'u8', 'lb': 's8', 'lhu': 'u16', 'lh': 's16'}
_MASKS = {0xFF: 'u8', 0xFFFF: 'u16'}


def _text(raw):
    return ' '.join(_COMMENT.sub('', raw).split())


def _name(register):
    """The register as a listing reads: $a0, and $f12/$f14 for the float pair."""
    return {'fa0': '$f12', 'fa1': '$f14'}.get(register, '$' + register)


def _unconditional(op, rest):
    if op in _UNCONDITIONAL:
        return True
    regs = _REG.findall(rest)
    return op == 'beq' and len(regs) == 2 and regs[0] == regs[1]  # `beq $zero, $zero`: a `b` some listings keep


def read(asm):
    """{'count', 'registers', 'evidence'}: how many parameters the entry path proves (a lower bound: the highest
    argument register read before written, plus one), the registers read that way and the instruction that read each."""
    rows = [row for row in parse(asm) if not row[4]]
    written, evidence, homes = set(), {}, {}

    def step(row):
        op, rest, raw = row[1], row[2], row[3]
        reads, writes = effects(op, rest)
        stored = _REG.findall(rest)[:1] if op in _STORES and _SP_SLOT.search(rest) else []
        for register in INT_ARGS + FLOAT_ARGS:
            if register in reads and register not in written:
                if stored == [register] and register in INT_ARGS:
                    homes.setdefault(register, _text(raw))
                else:
                    evidence.setdefault(register, _text(raw))
        written.update(writes)

    at, steps = 0, 0
    while at < len(rows) and steps < WINDOW:
        op, rest = rows[at][1], rows[at][2]
        step(rows[at])
        steps += 1
        if op in _LINKS or _unconditional(op, rest):
            if at + 1 < len(rows):
                step(rows[at + 1])  # the delay slot runs before the callee or the jump's target
            break
        if op in _LIKELY:
            at += 2  # falling through annuls the delay slot
            continue
        at += 1
    if not ('a2' in homes and 'a3' in homes):
        for register, raw in homes.items():
            evidence.setdefault(register, raw)
    order = INT_ARGS + FLOAT_ARGS
    registers = sorted(evidence, key=order.index)
    count = max([INT_ARGS.index(r) + 1 for r in registers if r in INT_ARGS]
                + [FLOAT_ARGS.index(r) + 1 for r in registers if r in FLOAT_ARGS], default=0)
    return {'count': count, 'registers': [_name(r) for r in registers],
            'evidence': {_name(r): evidence[r] for r in registers}}


def ignores(asm, register, listing=lambda name: None, depth=3):
    """Whether no run of the code can use what the caller left in `register` ($a0-$a3): nothing reads it before the listing
    writes it, and every callee it is handed to before that ignores it too (`listing(name)`: that one's assembly)."""
    name = register.lstrip('$')
    rows = [row for row in parse(asm) if not row[4]]
    for at, (_, op, rest, _, _) in enumerate(rows):
        reads, writes = effects(op, rest)
        if name in reads:
            return False
        if name in writes:
            return True
        if op in _LINKS:
            if at + 1 < len(rows):
                slot_reads, slot_writes = effects(rows[at + 1][1], rows[at + 1][2])
                if name in slot_reads:
                    return False
                if name in slot_writes:
                    return True  # (the delay slot runs before the callee)
            passed = listing(rest.split()[0]) if op == 'jal' and depth and rest.split() else None
            if not passed or not ignores(passed, register, listing, depth - 1):
                return False
    return bool(rows)


def _ctype(op, rest):
    if op in _LOADS:
        return _LOADS[op]
    if op == 'andi':
        try:
            return _MASKS.get(int(rest.rsplit(',', 1)[-1].strip(), 0))
        except ValueError:
            return None
    return None


def _note(held, row):
    _, writes = effects(row[1], row[2])
    for register in INT_ARGS:
        if register in writes and register not in held:
            held[register] = {'instruction': _text(row[3]), 'ctype': _ctype(row[1], row[2])}


def holders(asm):
    """[{'callee', 'held': {'$aN': {'instruction', 'ctype'}}}] for each `jal` of a listing, in order: the instruction
    that last wrote each of $a0-$a3 on the straight line into the call (see the module's docstring), and the C type
    its form suggests ('u16' for an `andi ..., 0xFFFF` or `lhu`; None when it says nothing)."""
    rows = parse(asm)
    out = []
    for at, (_, op, rest, _raw, label) in enumerate(rows):
        if label or op != 'jal' or not rest.split():
            continue
        held = {}
        if at + 1 < len(rows) and not rows[at + 1][4]:
            _note(held, rows[at + 1])  # the delay slot is the last thing before the callee runs
        seen = 0
        for back in range(at - 1, -1, -1):
            row = rows[back]
            if row[4] or seen >= BACK:
                break  # a label: another path joins here with registers this one cannot see
            if row[1] in _LINKS or _unconditional(row[1], row[2]):
                break  # a call clobbers the argument registers; nothing falls through a jump
            seen += 1
            before = rows[back - 1] if back and not rows[back - 1][4] else None
            if before is not None and (before[1] in _LINKS or _unconditional(before[1], before[2])):
                break  # the delay slot of the call or jump before: its write was not for this call
            if before is not None and before[1] in _LIKELY:
                continue  # annulled on the way here
            _note(held, row)
        out.append({'callee': rest.split()[0], 'held': {_name(r): held[r] for r in INT_ARGS if r in held}})
    return out
