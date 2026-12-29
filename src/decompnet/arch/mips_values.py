"""What a MIPS body stores and passes, read forward through its words: the constants, addresses and copies in registers.

`read` gives every store's value and every call's arguments as far as straight code says them: ('int', n), ('address', the
relocation's symbol or address, addend), ('copy', register) for a move from a register the code set earlier, or None. A
label ends what is known (another path reaches it), a call ends what its callee may change."""

LO16, HI16, JUMP = 6, 5, 4
STORES = {40: 1, 41: 2, 43: 4, 57: 4}  # sb sh sw swc1
SAVED = {0, *range(16, 24), 28, 29, 30}
BRANCHES = {1, 4, 5, 6, 7, 20, 21, 22, 23}
LIKELY = {20, 21, 22, 23}


def written(word):
    """The general register an instruction writes, or None."""
    op, rs, rt, rd = word >> 26, word >> 21 & 31, word >> 16 & 31, word >> 11 & 31
    if op == 0:
        return rd if rd and word & 63 not in (8, 17, 19) and not 24 <= word & 63 < 32 else None
    if op == 3 or op == 1 and rt & 16:
        return 31
    if 8 <= op <= 15 or 24 <= op <= 27 or 32 <= op <= 39 or op in (48, 52, 55, 56, 60) or op in (16, 17, 18) and rs in (0, 1, 2):
        return rt or None
    return None


def calls_out(word):
    """Whether an instruction calls a function (`jal`, `jalr`)."""
    return word >> 26 == 3 or word >> 26 == 0 and word & 63 == 9


def _likely(word):
    """A branch whose delay slot runs only when it is taken (`beql`, `bc1tl`)."""
    op, rs, rt = word >> 26, word >> 21 & 31, word >> 16 & 31
    return op in LIKELY or op == 1 and rt & 2 != 0 or op == 17 and rs == 8 and rt & 2 != 0


def _signed(word):
    value = word & 0xffff
    return value - 0x10000 if value & 0x8000 else value


def labels(words) -> set[int]:
    """The instructions a branch of the body goes to."""
    out = set()
    for i, word in enumerate(words):
        op = word >> 26
        if op in BRANCHES or op == 17 and word >> 21 & 31 == 8:
            out.add(i + 1 + _signed(word))
    return out


def read(words, refs):
    """({instruction: (size, value, base register, offset)} of the stores, {instruction of a jal: {argument: value}}).
    `refs`: {instruction: (relocation type, symbol, addend)}. Arguments 0-3 are $a0-$a3 set since the last call, 4 and up
    the words stored for it at 0x10($sp) onward."""
    ends = labels(words)
    known, floats, high = {0: ('int', 0)}, {}, {}
    stores, calls, arguments, pending, skipped = {}, {}, {}, None, None

    def value(register):
        return known.get(register)

    def put(register, what):
        if register:
            known[register] = what
            high.pop(register, None)
            if 4 <= register <= 7:
                arguments[register - 4] = what

    for i, word in enumerate(words):
        if i in ends:
            known, floats, high = {0: ('int', 0)}, {}, {}
        op, rs, rt, rd = word >> 26, word >> 21 & 31, word >> 16 & 31, word >> 11 & 31
        ref = refs.get(i)
        if i and _likely(words[i - 1]):
            skipped = (i, dict(known), dict(floats), dict(high), dict(arguments))
        if op == 15:
            put(rt, None if ref else ('int', (word & 0xffff) << 16))
            if ref:
                high[rt] = ref[1]
        elif op == 9:
            if ref and ref[0] == LO16:
                put(rt, ('address', ref[1], ref[2]))
            elif rs in known and known[rs] and known[rs][0] == 'int':
                put(rt, ('int', known[rs][1] + _signed(word) & 0xffffffff))
            elif _signed(word) == 0 and rs != 29:
                put(rt, value(rs) or ('copy', rs))
            else:
                put(rt, None)
        elif op == 13 and known.get(rs) and known[rs][0] == 'int':
            put(rt, ('int', known[rs][1] | word & 0xffff))
        elif op == 0 and word & 63 in (33, 37, 45) and 0 in (rs, rt) and rd:  # move
            source = rs or rt
            put(rd, value(source) or ('copy', source))
        elif op in STORES:
            what = floats.get(rt) if op == 57 else value(rt)
            stores[i] = (STORES[op], what, rs, None if ref else _signed(word), ref)
            if rs == 29 and ref is None and _signed(word) >= 16 and _signed(word) % 4 == 0:
                arguments[_signed(word) // 4] = what
        elif op == 17 and rs == 4:  # mtc1
            floats[rd] = value(rt)
        elif op == 17 and rs == 8:
            pass
        elif op == 17 and rs in (16, 17, 20, 21):
            if word & 63 < 48:  # an arithmetic result; a compare writes no register
                floats[word >> 6 & 31] = None
        elif op in (49, 53):
            floats[rt] = None
        elif op == 0:
            put(rd, None)
        elif 8 <= op <= 14 or 32 <= op <= 38 or op == 55 or op == 17 and rs in (0, 2):
            put(rt, None)
        if skipped and skipped[0] == i:  # (the path that falls through never ran it)
            known, floats, high, arguments = skipped[1:]
            skipped = None
        if pending is not None and pending == i - 1:
            if words[pending] >> 26 == 3:
                calls[pending] = dict(arguments)
            arguments = {}
            known = {r: v for r, v in known.items() if r in SAVED}
            floats, pending = {}, None
        if calls_out(word):
            pending = i
    return stores, calls
