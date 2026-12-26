"""An unaligned word of a global, given to m2c as one address.

A `lwl`/`lwr` pair on a symbol is two assembler macros, and each builds its own address in $at:

    lui $at, %hi(D); addu $at, $at, $v0; lwl $v1, %lo(D)($at); lui $at, %hi(D + 0x3); addu $at, $at, $v0; lwr $v1, %lo(D + 0x3)($at)

m2c joins the halves only when both go through one base, `0($at)` and `3($at)`. Read as above it says "Unable to handle lwr;
missing a corresponding lwl", and a draft with an error in it is no draft: 59 open functions of the KMC GCC games had none.
So the first half forms the whole address and the second reuses it. Stores (`swl`/`swr`) are the same."""
import re

_INSN = re.compile(r'^(?P<lead>[ \t]*(?:/\*.*?\*/)?[ \t]*)(?P<op>[a-z][\w.]*)[ \t]+(?P<args>[^#\n]*?)[ \t]*(?:#.*)?$')
_HALF = re.compile(r'(\$\w+)\s*,\s*%lo\((?P<symbol>[^()]+)\)\(\$at\)$')
_PLACE = re.compile(r'(?P<name>[A-Za-z_][\w.$]*?)(?P<offsets>(?:\s*\+\s*(?:0[xX][0-9A-Fa-f]+|\d+))*)$')
_ADDRESS = re.compile(r'(?:D|func|jtbl)_([0-9A-F]{8})$')


def _place(text):
    """('' or a name, a number): the address an automatic name states, else the offset from the name."""
    found = _PLACE.match(text.strip())
    if not found:
        return None
    offset = sum(int(one, 0) for one in re.findall(r'0[xX][0-9A-Fa-f]+|\d+', found['offsets']))
    stated = _ADDRESS.match(found['name'])
    return ('', int(stated[1], 16) + offset) if stated else (found['name'], offset)


def _accesses(lines):
    """The halves of `lines`: (its lines' numbers, op, register, symbol, index or None), each one macro's run of lines."""
    code = [(i, found['op'], found['args']) for i, line in enumerate(lines) if (found := _INSN.match(line))]
    for at, (i, op, args) in enumerate(code):
        half = _HALF.match(args) if op in ('lwl', 'lwr', 'swl', 'swr') else None
        if not half or not at:
            continue
        numbers, index, back = [i], None, at - 1
        if code[back][1] == 'addu' and (added := re.fullmatch(r'\$at\s*,\s*\$at\s*,\s*(\$\w+)', code[back][2])):
            index = added[1]
            numbers.insert(0, code[back][0])
            back -= 1
        high = re.fullmatch(r'\$at\s*,\s*%hi\(([^()]+)\)', code[back][2]) if back >= 0 and code[back][1] == 'lui' else None
        if high and high[1].replace(' ', '') == half['symbol'].replace(' ', ''):
            yield [code[back][0], *numbers], op, half[1], half['symbol'], index


def one_address(asm):
    """`asm` with each such pair through one base register, or `asm` itself."""
    if 'lwr' not in asm and 'swr' not in asm:
        return asm
    lines = asm.split('\n')
    drop, new = set(), {}
    halves = list(_accesses(lines))
    for first, second in zip(halves, halves[1:]):
        (one, op, register, symbol, index), (two, other, same, end, again) = first, second
        if op[:2] != other[:2] or {op[2], other[2]} != {'l', 'r'} or register != same or index != again or one[0] in drop:
            continue
        if any(re.search(r'\$at\b', line) or re.match(r'\s*\.?L?\w+:', line) for line in lines[one[-1] + 1:two[0]]):
            continue  # $at has another value by then, or a jump arrives there
        low, high = _place(symbol), _place(end)
        if not low or not high or low[0] != high[0] or abs(high[1] - low[1]) != 3:
            continue
        ahead = high[1] > low[1]  # (a little-endian pair names its last byte first)
        base = symbol if ahead else end
        lead = _INSN.match(lines[one[0]])['lead']
        head = [f'{lead}lui $at, %hi({base})', f'{lead}addiu $at, $at, %lo({base})', *([f'{lead}addu $at, $at, {index}'] if index else [])]
        new[one[0]] = [*head, f'{lead}{op} {register}, {0 if ahead else 3}($at)']
        new[two[0]] = [f'{lead}{other} {same}, {3 if ahead else 0}($at)']
        drop.update(one + two)
    if not new:
        return asm
    return '\n'.join(text for i, line in enumerate(lines) for text in new.get(i, [] if i in drop else [line]))


def applies(asm):
    """Whether `asm` has such a pair: a draft made before this read it wrongly, or there is none."""
    return one_address(asm) is not asm
