"""A short string copied by the built-in memcpy, with its text from the ROM (GCC 2.x on the N64).

`__builtin_memcpy(id, "IMF", 4);` loads the literal straight from .rodata, one unaligned word at a time and each half through
$at: `lui $at, %hi(D); lwl $v0, %lo(D)($at); lui $at, %hi(D + 3); lwr $v0, %lo(D + 3)($at)`. Every spelling with the symbol
(a struct assignment, a memcpy from `D`) puts the symbol's address in a register first, so no rewrite of the C gets there,
and only the ROM knows the text (a save-file header, KMC GCC 2.7.2: 4255 -> 3600 by this alone, 505 -> 0 as its last step).

A table's element is read through $at as well, with an index added: that is no literal."""
import logging
import re

FAMILY = 'rodata_literal'
FAMILIES = (FAMILY,)
LARGEST = 32  # bytes: GCC 2.x moves a longer block in a loop or through registers it loads first
_HALF = re.compile(r'\blui\s+\$at\s*,\s*%hi\(([A-Za-z_]\w*)\)[^\n]*\n[^\n]*\blwl\s+\$\w+\s*,\s*%lo\(\1\)\(\$at\)')
_TYPE = r'(?:struct\s+)?[A-Za-z_]\w*'
_NUMBER = r'0x[0-9A-Fa-f]+|\d+'
_COPY = re.compile(
    r'(?P<indent>[ \t]*)(?P<to>[^=;\n]+?) = (?:\((?:' + _TYPE + r')\) )?(?:M2C_UNALIGNED32\((?:M2C_FIELD\(&?(?P<field>\w+), ' + _TYPE
    + r' \*, (?P<at>' + _NUMBER + r')\)|\*?&?(?P<plain>\w+))\)|\*\((?P<record>' + _TYPE + r') \*\) ?&?(?P<whole>\w+));[ \t]*\n')


def _destination(text):
    """(base, offset) of the place a statement writes, as an address: `M2C_FIELD(p, T *, 4)` is ('(u8 *)p', 4)."""
    if found := re.fullmatch(r'M2C_FIELD\((&?[\w.\->\[\]]+), ' + _TYPE + r' \*, (' + _NUMBER + r')\)', text):
        return f'(u8 *){found[1]}', int(found[2], 0)
    if found := re.fullmatch(r'\*\(' + _TYPE + r' \*\) ?(\((?:[^()]|\([^()]*\))*\)|\w+)', text):
        return f'(u8 *){found[1]}', 0
    if re.fullmatch(r'[A-Za-z_][\w.\->\[\]]*', text):
        return f'(u8 *)&{text}', 0
    return None


def _spelled(data):
    """The bytes as C text when they are a string that ends inside them, or None."""
    body = data.rstrip(b'\0')
    if not body or len(body) == len(data) or any(not (0x20 <= one < 0x7F or one in (9, 10)) for one in body):
        return None
    return ''.join({'\\': '\\\\', '"': '\\"', '\n': '\\n', '\t': '\\t'}.get(chr(one), chr(one)) for one in body)


def variants(source, name, data):
    """[(family, child)], at most one: every such copy from a symbol in `data` ({symbol: hex}, `read`'s) as a memcpy."""
    from ..forks.csource import _blank, find
    span = find(source, name) if data else None
    if span is None:
        return []
    clean, edits = _blank(source), []
    for symbol, values in data.items():
        values = bytes.fromhex(values)
        uses = [found.start() for found in re.finditer(rf'\b{re.escape(symbol)}\b', clean) if span[0] <= found.start() < span[1]]
        if not uses:
            continue
        at = start = clean.rfind('\n', 0, uses[0]) + 1
        first = None
        size = seen = 0
        while found := _COPY.match(clean, at):
            to, offset = _destination(found['to'].strip()), int(found['at'] or '0', 0)
            if (found['field'] or found['plain'] or found['whole']) != symbol or to is None or offset != size:
                break
            if first is not None and (to[0], to[1]) != (first[0], first[1] + size):
                break
            first, size, at, seen = first or to, size + 4, found.end(), seen + 1
        text = _spelled(values[:size]) if size else None
        if text is None or seen != len(uses):  # (read elsewhere too: a global, not the literal)
            continue
        indent = re.match(r'[ \t]*', clean[start:])[0]
        address = f'{first[0]} + {first[1]:#x}' if first[1] else first[0]
        edits.append((start, at, f'{indent}__builtin_memcpy({address}, "{text}", {size});\n'))
    for start, end, text in sorted(edits, reverse=True):
        source = source[:start] + text + source[end:]
    return [(FAMILY, source)] if edits else []


def read(net, proj, fn):
    """{symbol: its bytes as hex} for the symbols `fn` loads as GCC loads a literal; {} when there are none or no way to read.
    Plain JSON: the skill's judge worker sends it."""
    from ..network import compiler_for
    try:
        asm = dict(fn).get('asm') or ''
        names = set(_HALF.findall(asm)) if 'lwl' in asm else ()
        if not names or proj['arch'] != 'mips' or not net.is_rom(proj) or not str(
                compiler_for(net.cfg(proj), fn['vram'], fn).get('toolchain') or '').startswith(('gcc-2', 'sn-n64')):
            return {}
        symbols, reader = net.symbols(proj['id']), net.reader(proj, fn)
        own, rename = getattr(reader, 'own_image', None), getattr(net, 'rename_tokens', None)
        out = {}
        for name in sorted(names):
            address = symbols.resolve(name)
            for size in (LARGEST, 16, 8, 4) if isinstance(address, int) else ():
                try:
                    values = reader(address, size) or (own(address, size) if own else None)
                except Exception:  # noqa: BLE001 - an address several overlays cover: no guess
                    values = None
                if values:
                    out[name] = bytes(values).hex()
                    if rename:
                        out.setdefault(rename(proj, name), out[name])
                    break
        return out
    except Exception:  # noqa: BLE001 - one more lead, not a step anything waits on
        logging.getLogger('decompdecomp').info('rodata literals failed for %s', dict(fn).get('name'), exc_info=True)
        return {}


def measured(net, proj, fn, source):
    """`variants` for a caller that holds the project."""
    return variants(source, fn['name'], read(net, proj, fn))
