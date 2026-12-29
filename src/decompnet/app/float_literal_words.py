"""The words a function's float and double constants hold, for the library's float_literal_global and double_literal_global.

m2c names a float constant the compiler put in its literal pool by its address (`extern f32 D_8000930C;`), and the
fix is the literal itself (`500.0f`): decomprepair.float_literal_global writes it, but the value is game data the C
cannot show. This reads it, read only, from the ROM: for each symbol the target's code loads with `lwc1` through `$at`
(`%lo`, GCC's literal-pool load) or `$gp` (`%gp_rel`), the 32-bit word at its address in the game's byte order, only when
- the symbol is referred to by this function alone (the cross-references of every function's relocations): a literal
  belongs to one function's pool, while a global another function reads or writes is a variable;
- the word is a plausible float literal (the library's `literal`: normal, finite, not zero, magnitude 2**-32..2**32,
  so a pointer or a small integer is never offered).
A symbol the function also stores to, or takes the address of, is a variable whatever its bytes say (`changed`). Bytes that
no segment of the split maps, or that several banks or overlays give differently (a game whose captured memory shows
other code at the address: the judge compares the literal's bytes, so a wrong word only costs one compile), are read at
the code's own ROM offset, which past an image's data is another file's bytes: there a
symbol known as .bss has no word, and a value nobody would write (`written`) needs a plainer constant of the same function
near it. A racing game's globals had read as literals of up to 1e14, each of them one more child to judge.
A symbol loaded with `ldc1` the same way is a double: its eight bytes are read and handed to decomprepair's
double_literal_global (the same plausibility test: a normal finite double, not zero, magnitude 2**-64..2**64). So is a
double IDO -mips1 loads as two `lwc1`, `%lo(S)` and `%lo(S + 0x4)` (`_split_doubles`), and a
symbol GAS's `li.d` loads into a pair of general registers, `lui $at, %hi(S)` then `lw $s4, %lo(S)($at)` and `lw $s5,
%lo(S+4)($at)` (a double a loop keeps in saved registers across its calls; a global read into a pair goes through its own
destination registers, and an indexed table read has an `addu $at` between). A raw `lui $at` / `lwc1` pair of an overlay linked without its KSEG0 bit names its pool word by address (`raw_loads`); such a word
may be 0.0 too, beside another of the function's raw words that is plainly a constant. A symbol loaded both ways is not a constant. Every MIPS ROM console with a float unit reaches it the same way (the N64, the PS2, the PSP); the PS1 has no float unit
and no `lwc1`, so nothing is found there. Project-mode games read their constants from their own source, and the other
processors (PowerPC's `lfs` from the small data, x86's `fld`) have no reader yet: ROADMAP.md."""
import math
import re
import struct

from ..network import AmbiguousRead

LIMIT = 256  # symbols per function (a 3,047-instruction N64 renderer loads 109 pool constants; the library combines them all)
_LOAD = re.compile(r'\b(lwc1|ldc1)\s+\$\w+\s*,\s*%(?:lo\(\s*([A-Za-z_]\w*)\s*\)\s*\(\s*\$at\s*\)|gp_rel\(\s*([A-Za-z_]\w*)\s*\)\s*\(\s*\$gp\s*\))')


_WORD_LOAD = re.compile(r'lwc1\s+\$\w+\s*,\s*%lo\(\s*([A-Za-z_]\w*)\s*(\+\s*(?:0x)?4\s*)?\)\s*\(\s*\$at\s*\)')
_LUI_SYMBOL = re.compile(r'lui\s+\$at\s*,\s*%hi\(\s*([A-Za-z_]\w*)\s*\)')
_PAIR = re.compile(r'lw\s+\$\w+\s*,\s*%lo\(\s*([A-Za-z_]\w*)\s*\)\s*\(\s*\$at\s*\)')
_SECOND = re.compile(r'lw\s+\$\w+\s*,\s*%lo\([^)]*\)\s*\(\s*\$at\s*\)')


_LUI_AT = re.compile(r'lui\s+\$at\s*,\s*(-?(?:0x[0-9A-Fa-f]+|\d+))\s*$')
_RAW = re.compile(r'(lwc1|ldc1|\w+)\s+[^,]+,\s*(-?(?:0x[0-9A-Fa-f]+|\d+))\(\$at\)\s*$')


def raw_loads(asm: str) -> dict[str, int]:
    """{automatic name: bytes loaded} for pool constants an N64 overlay linked without its KSEG0 bit loads as raw numbers,
    `lui $at, 0x21` then `lwc1 $f0, -0x1C2C($at)` (no symbol, so no `%lo`): the name is the address the pair makes
    (`D_0020E3D4`), as the library's raw_float_loads reads it. An address the code also reaches any other way through
    `$at` (a store, a word load, `addiu`) is a variable and left out, as the library does."""
    from ..rom.split import pool_loads_as_numbers
    high = None
    sizes: dict[str, int] = {}
    for _, code in ((0, re.sub(r'/\*.*?\*/', ' ', line).strip()) for line in pool_loads_as_numbers(asm or '').splitlines()):
        if not code or code.endswith(':'):
            continue
        lui = _LUI_AT.match(code)
        if lui:
            high = (int(lui[1], 0) & 0xFFFF) << 16
            continue
        raw = _RAW.match(code) if high is not None else None
        if raw is None:
            continue
        name = f"D_{(high + int(raw[2], 0)) & 0xFFFFFFFF:08X}"
        size = 4 if raw[1] == 'lwc1' else 8 if raw[1] == 'ldc1' else 0
        if sizes.setdefault(name, size) != size:
            sizes[name] = 0
    return {name: size for name, size in sizes.items() if size}


def _second_word(name: str) -> str | None:
    """The automatic name of the word four bytes into `name`."""
    return f'D_{int(name[2:], 16) + 4:08X}' if re.fullmatch(r'D_[0-9A-F]{8}', name) else None


def _split_doubles(codes: list[str]) -> list[tuple[str, int]]:
    """[(symbol, line)] of the doubles -mips1 loads as two `lwc1`, having no `ldc1`: `%lo(S)` and `%lo(S + 0x4)`, in either
    order and with other instructions between them. A listing may also name the second word `D_<S+4>`, and the one `lui`
    of the pair after it: then no `lui` names S, which tells the pair from two floats side by side."""
    low: dict[str, int] = {}
    offsets = set()
    for at, code in enumerate(codes):
        word = _WORD_LOAD.match(code)
        if word:
            if word[2]:
                offsets.add(word[1])
            else:
                low.setdefault(word[1], at)
    high = {m[1] for code in codes for m in [_LUI_SYMBOL.match(code)] if m}
    return [(name, at) for name, at in low.items()
            if name in offsets or (_second_word(name) in low and _second_word(name) in high and name not in high)]


def loads(asm: str) -> dict[str, int]:
    """{symbol: bytes loaded (4 for lwc1, 8 for ldc1 or a `lui $at; lw; lw` register pair)} for the symbols `asm` loads the
    way a literal is loaded, in order of first use; a symbol loaded at both widths is left out."""
    found: list[tuple[int, str, int]] = []
    for match in _LOAD.finditer(asm or ''):
        found.append((match.start(), match[2] or match[3], 4 if match[1] == 'lwc1' else 8))
    lines = [(m.start(), re.sub(r'/\*.*?\*/', ' ', m[0]).strip()) for m in re.finditer(r'[^\n]+', asm or '')]
    lines = [(at, code) for at, code in lines if code and not code.endswith(':')]
    for (_, high), (at, first), (_, second) in zip(lines, lines[1:], lines[2:]):
        pair = _PAIR.match(first)
        if pair and re.match(r'lui\s+\$at\s*,\s*%hi\(\s*' + pair[1] + r'\s*\)', high) and _SECOND.match(second):
            found.append((at, pair[1], 8))
    for name, at in _split_doubles([code for _, code in lines]):
        found = [entry for entry in found if entry[1] not in (name, _second_word(name))] + [(lines[at][0], name, 8)]
    out: dict[str, int] = {}
    for _, name, size in sorted(found):
        if out.setdefault(name, size) != size:
            out[name] = 0
    for name, size in raw_loads(asm).items():
        out.setdefault(name, size)
    return {name: size for name, size in list(out.items())[:LIMIT] if size}


ADDRESS_FAMILY = 'address_literal'
_AT_ADDRESS = re.compile(r'\*\s*\(\s*(f32|f64)\s*\*\s*\)\s*(0x[0-9A-Fa-f]+)\b(?!\s*(?:=(?!=)|[-+*/]=))')


def at_addresses(source: str, words: dict) -> str:
    """`source` with each read m2c wrote by address, `*(f64 *) 0x13B108`, as the literal `words` holds for it (an overlay
    linked without its KSEG0 bit names no symbol, `raw_loads`, so the families that write literals never saw these).
    A store, a width the words don't have and an address with no word stay as they are."""
    if not words or '0x' not in source:
        return source

    def literal(match):
        word = words.get(f'D_{int(match[2], 16) & 0xFFFFFFFF:08X}')
        if word is None or (match[1] == 'f32') != (word < 1 << 32) and word:
            return match[0]
        if not word:
            return '0.0f' if match[1] == 'f32' else '0.0'
        try:
            if match[1] == 'f64':
                from decomprepair.double_literal_global import literal as written_out
            else:
                from decomprepair.float_literal_global import literal as written_out
        except ImportError:
            return match[0]
        return written_out(word) or match[0]
    return _AT_ADDRESS.sub(literal, source)


def candidates(asm: str) -> list[str]:
    """The symbols `asm` loads as floats or doubles the way a literal is loaded, in order of first use."""
    return list(loads(asm))


def plausible(word: int, size: int = 4) -> bool:
    try:
        if size == 8:
            from decomprepair.double_literal_global import literal
        else:
            from decomprepair.float_literal_global import literal
    except ImportError:  # (a library older than the family)
        return False
    return literal(word) is not None


_CHANGED = re.compile(r'\b(?:s[bhwd]|s[wd]c1|sw[lr]|sd[lr]|addiu)\s[^\n%]*%(?:lo|gp_rel)\(\s*([A-Za-z_]\w*)\s*\)')
NEAR = 0x1000  # bytes between two constants of one pool (a file's constants lie together)


def changed(asm: str) -> set[str]:
    """The symbols `asm` stores to, takes the address of or reads by index (`lui $at, %hi(T)`, `addu $at, $at, $t3`, `lwc1
    %lo(T)($at)`): variables and tables, though it also loads them as a constant is."""
    out, high = set(_CHANGED.findall(asm or '')), None
    for line in (asm or '').splitlines():
        code = re.sub(r'/\*.*?\*/', ' ', line).strip()
        if lui := _LUI_SYMBOL.match(code):
            high = lui[1]
        elif re.match(r'lui\s+\$at\b', code):
            high = None
        elif high and re.match(r'addu\s+\$at\s*,', code):
            out.add(high)
    return out


def written(word: int, size: int = 4) -> bool:
    """Whether this looks like a number somebody wrote in C: a few digits, a power of two, or such a number's reciprocal or
    multiple of pi. About one in twenty of any other bytes does."""
    if word & (0xFFF if size == 4 else 0xFFFFFFFF) == 0:
        return True
    value = abs(struct.unpack('>' + ('f' if size == 4 else 'd'), word.to_bytes(size, 'big'))[0])
    if not value or not math.isfinite(value):
        return False
    close = 3e-7 if size == 4 else 1e-14
    return any(abs(float(f'{v:.4e}') / v - 1) < close for v in (value, 1 / value, value / math.pi, math.pi / value))


def _constants(found, size_of):
    """The entries of `found` ({name: (address, word)}, read where no segment is mapped) that are constants and not another
    file's bytes: those that look `written`, and those within NEAR of one that does."""
    plain = [address for name, (address, word) in found.items() if word and written(word, size_of[name])]
    return {name for name, (address, _) in found.items() if any(abs(address - other) <= NEAR for other in plain)}


def read(net, proj, fn) -> dict[str, int]:
    """{symbol: word} for the float constants of `fn` (module docstring); {} when there are none or no way to read.
    Asked at every step of a search, so kept per function and assembly text (a few hundred entries at most)."""
    try:
        asm = dict(fn).get('asm') or ''
        variables = changed(asm)
        names = tuple((name, size) for name, size in loads(asm).items() if name not in variables)
        if not names:
            return {}
        cache = net.__dict__.setdefault('_float_literal_words', {})
        key = (proj['id'], fn['name'], fn['vram'], names)
    except Exception:  # (a row without its assembly or address: no words, never a failed search)
        return {}
    if key not in cache:
        if len(cache) > 512:
            cache.clear()
        cache[key] = _read(net, proj, fn, names, frozenset(raw_loads(asm)))
    return _with_current_names(net, proj, cache[key])


def _with_current_names(net, proj, words):
    """`words` under each symbol's name now as well. The stored assembly keeps the name it was split with (`D_802530F0`),
    while a draft made after a rename reads `sSpatialEdgeEpsilon` and is given the assembly under that name
    (repair_asm): asked only for the old name, the library offered no literal for a renamed constant."""
    out = dict(words)
    rename = getattr(net, 'rename_tokens', None)
    for name, word in words.items() if rename else ():
        out.setdefault(rename(proj, name), word)
    return out


def _read(net, proj, fn, names, raw=frozenset()):
    try:
        if not net.is_rom(proj) or proj['arch'] != 'mips':
            return {}
        symbols = net.symbols(proj['id'])
        references = net.xrefs(proj)
        used_by = references['used_by']
        used_by_ids = references.get('used_by_ids')
        reader = net.reader(proj, fn)
        endian = '>' if net.cfg(proj).get('big_endian', True) else '<'
    except Exception:  # (a project without its ROM or symbols: no words, never a failed draft)
        return {}
    out, zeros, unmapped = {}, {}, {}
    by_address = getattr(symbols, 'by_addr', {})
    for name, size in names:
        # An automatic name (D_800042C0) may have no symbol: data the import never listed, its address in its name.
        address = symbols.resolve(name)
        if not isinstance(address, int) and re.fullmatch(r'D_[0-9A-F]{8}', name):
            address = int(name[2:], 16)  # a raw pool address (raw_loads): the name is the address
        if not isinstance(address, int) or used_by.get(address, set()) - {fn['vram']}:
            continue
        if used_by_ids is not None and used_by_ids.get(address, set()) - {fn['id']}:
            continue  # another bank may have the same runtime address
        try:
            data = reader(address, size)
        except AmbiguousRead:  # (banks or overlays disagree; the constant pool loaded with the code still decides)
            data = None
        except Exception:
            continue
        if data is None and (own := getattr(reader, 'own_image', None)) is not None:
            # An overlay's constants between its code and the next segment are mapped by nothing, but loaded with
            # that code: the judge checks them there (rom/match.py, data_read), so the draft reads them there too.
            if getattr(by_address.get(address), 'kind', None) == 'bss':
                continue
            try:
                data = own(address, size)
            except Exception:  # (as above)
                continue
            unmapped[name] = address
        if data is None or len(data) != size:
            continue
        word = struct.unpack(endian + ('I' if size == 4 else 'Q'), bytes(data))[0]
        if plausible(word, size):
            out[name] = word
        elif word == 0 and name in raw:
            zeros[name] = word
    if unmapped:
        found = {name: (address, out[name]) for name, address in unmapped.items() if name in out}
        kept = _constants(found, dict(names))
        out = {name: word for name, word in out.items() if name not in found or name in kept}
    # A raw pool load (raw_loads) of 0.0: a zero word may as well be a variable, so only beside another raw one that is
    # plainly a constant (a Shadowman pow() loads 0.0 three times from its pool, and matched only with all three written).
    return out | zeros if any(name in raw for name in out) else out
