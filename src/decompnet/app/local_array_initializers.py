"""A local array's initializer, written with its values from the ROM (IDO).

`s16 speeds[3] = { 15, 0, 30 };` in a function is a copy of the values from .rodata to the frame, and m2c shows the copy:
`M2C_FIELD(&sp4, s32 *, 0) = M2C_FIELD(D_8019289C, s32 *, 0); M2C_FIELD(&sp4, u16 *, 4) = D_801928A0;`. IDO allocates that
copy's registers otherwise than an assignment's (an N64 racing game's function, IDO 5.3 -O1: 1075 as drafted, 800 as a record
assignment, 500 with the initializer), and no rewrite of the C knows the values. They are read here, as float_literal_words
reads a constant's, and the copy at the head of a block becomes the declaration.

GCC writes the same code for a copy from a symbol, which the repair library's symbol_stack_block_copy already gives; the
other processors' drafts have no such reader (ROADMAP.md)."""
import logging
import re
import struct

from . import float_literal_words

FAMILY = 'local_array_initializer'
FAMILIES = (FAMILY,)
LARGEST = 0x100  # bytes: a larger one is a table copied by a loop or a call
_WIDTHS = {'s8': 1, 'u8': 1, 's16': 2, 'u16': 2, 's32': 4, 'u32': 4, 'f32': 4, 'M2C_UNK': 4, 'M2C_UNK32': 4, 'M2C_UNK16': 2,
           'M2C_UNK8': 1}
_KIND = '|'.join(sorted(_WIDTHS, key=len, reverse=True))
_NUMBER = r'0x[0-9A-Fa-f]+|\d+'
_STATEMENT = re.compile(
    rf'[ \t]*(?:M2C_FIELD\(&(?P<base>sp[0-9A-F]+), (?P<wide>{_KIND}) \*, (?P<at>{_NUMBER})\)|(?P<slot>sp[0-9A-F]+)) = '
    rf'(?:\((?:{_KIND})\) )?(?:M2C_FIELD\(&?(?P<symbol>[A-Za-z_]\w*), (?P<read>{_KIND}) \*, (?P<offset>{_NUMBER})\)|(?P<plain>[A-Za-z_]\w*));[ \t]*\n')
_DECLARED = re.compile(rf'(?m)^[ \t]*(?P<kind>{_KIND}) (?P<name>sp[0-9A-F]+);[^\n]*\n')


def _run(text, at, slots, resolve):
    """(end, frame offset, address, size, words, symbols) of the statements at `at` that copy one stretch of data to the frame:
    the widest first, each going on where the last stopped (in any order within the run)."""
    pieces, symbols, end = [], set(), at
    while hit := _STATEMENT.match(text, end):
        name = hit['symbol'] or hit['plain']
        address = resolve(name)
        if address is None or re.fullmatch(r'sp[0-9A-F]+|arg\d+|temp_\w+|var_\w+', name):
            break
        kind = hit['wide'] or slots.get(hit['slot'])
        if kind is None:
            break
        place = int((hit['base'] or hit['slot'])[2:], 16) + int(hit['at'] or '0', 0)
        address += int(hit['offset'] or '0', 0)
        if pieces and address - place != pieces[0][1] - pieces[0][0]:
            break
        pieces.append((place, address, _WIDTHS[kind], kind))
        symbols.add(name)
        end = hit.end()
    ordered = sorted(pieces)
    if len(ordered) < 2 or any(a[0] + a[2] != b[0] for a, b in zip(ordered, ordered[1:])):
        return None
    return end, ordered[0][0], ordered[0][1], sum(p[2] for p in ordered), ordered, symbols


def copied_by_ido(asm, symbol):
    """Every load of the copy from `symbol` goes to one of IDO's scratch registers, as an initializer's do. Loads through the
    FPU are members copied one by one (an N64 baseball game's two floats: 843 so, 1440 as an initializer); $v0, $v1 and $a0 in
    turn are GCC's block move, met in GCC files filed under an IDO profile (3997 against 4243),
    and so are three loads before the first store."""
    lines = asm.splitlines()
    place = re.compile(rf'%lo\({re.escape(symbol)}(?:\s*\+\s*\w+)?\)')
    load = r'\b(l[bhw]u?|lw[lr]|lwc1|ldc1|ld|l\.[sd])\s+(\$\w+)'
    into, batch = [], 0
    for number, line in enumerate(lines):
        if not place.search(line):
            continue
        if direct := re.search(load, line):
            into.append(direct[2])
        elif base := re.search(r'\baddiu\s+(\$\w+)', line):
            for after in lines[number + 1:number + 1 + 2 * LARGEST // 4]:
                if through := re.search(load + rf'.*\({re.escape(base[1])}\)', after):
                    into.append(through[2])
                    batch += 1
                    if batch == 3:
                        return False
                    if through[2] == base[1]:
                        break
                elif re.search(r'\bs[bhw]\s', after):
                    batch = 0
                elif re.search(rf'\b(?:jalr?|b\w*)\s|\s{re.escape(base[1])},', after):
                    break  # the register's next value, or the end of the straight run a copy is
    return bool(into) and all(re.fullmatch(r'\$(?:at|t\d)', register) for register in into)


def _text(data):
    body = data.rstrip(b'\0')
    if len(body) < 2 or len(body) == len(data) or any(not (0x20 <= c < 0x7F or c in (9, 10)) for c in body):
        return None
    return ''.join({'\\': '\\\\', '"': '\\"', '\n': '\\n', '\t': '\\t'}.get(chr(c), chr(c)) for c in body)


def _values(data, kind, big):
    code = {'s8': 'b', 'u8': 'B', 's16': 'h', 'u16': 'H', 's32': 'i', 'u32': 'I', 'f32': 'f'}[kind]
    out = struct.unpack(f"{'>' if big else '<'}{len(data) // _WIDTHS[kind]}{code}", data)
    if kind != 'f32':
        return [str(value) for value in out]
    return [_float(value) for value in out]


def _float(value):
    """The shortest spelling that is this f32."""
    for digits in range(1, 10):
        text = f'{value:.{digits}g}'
        if struct.pack('>f', float(text)) == struct.pack('>f', value):
            break
    return (text if re.search(r'[.e]', text) else text + '.0') + 'f'


def _element(body, base, pieces, data, big):
    """The array's element type: how the body reads it by index, else how the copy and the locals were typed."""
    if indexed := re.search(rf'\*\((\w+) \*\) ?\(\((?:u8|s8) \*\) ?&{base} \+ \(\w+ \* (\d+)\)\)', body):
        if _WIDTHS.get(indexed[1]) == int(indexed[2]):
            return indexed[1]
    narrow = min(piece[2] for piece in pieces)
    if narrow < 4:
        return 's16' if narrow == 2 else 'u8'
    words = struct.unpack(f"{'>' if big else '<'}{len(data) // 4}I", data)
    if any(words) and all(
            not word or float_literal_words.written(word) and 0x30000000 < word & 0x7FFFFFFF < 0x50000000 for word in words):
        return 'f32'
    if not any(words) and any(piece[3] == 'f32' for piece in pieces):
        return 'f32'
    return 's32'


def variants(source, name, data, big=True):
    """[(family, child)], at most one: every such copy at the head of a block as its array's initializer. `data` is `read`'s."""
    from ..forks.csource import _blank, find
    if not data:
        return []

    def resolve(symbol):
        if symbol in data:
            return int(data[symbol][0])
        return int(symbol[2:], 16) if re.fullmatch(r'D_[0-9A-F]{8}', symbol) else None

    def reader(address, size):
        for start, values in data.values():
            values = bytes.fromhex(values)
            if start <= address and address + size <= start + len(values):
                return values[address - start:address - start + size]
        return None
    span = find(source, name)
    if span is None:
        return []
    text = source
    changed = False
    for _ in range(16):
        span = find(text, name)
        clean = _blank(text)
        slots = {m['name']: m['kind'] for m in _DECLARED.finditer(clean, clean.find('{', *span), span[1])}
        for brace in re.finditer(r'\{[ \t]*\n', clean[:span[1]]):
            if brace.start() < clean.find('{', *span):
                continue
            made = _at(text, clean, span, brace.end(), slots, resolve, reader, big)
            if made:
                text, changed = made, True
                break
        else:
            break
    return [(FAMILY, text)] if changed else []


def _at(text, clean, span, head, slots, resolve, reader, big):
    """`text` with the copy that is the first statement of the block at `head` as an initializer, or None."""
    outer = head == clean.find('\n', clean.find('{', *span)) + 1
    start = head
    while hit := re.compile(r'[ \t]*(?:\n|(?:[A-Za-z_][\w ]*[ *]+)\w+(?:\[\w*\])*(?: = [^;{}()]*| = \{[^;]*\})?;[^\n]*\n)').match(clean, start):
        if hit.end() > span[1] or re.match(r'\s*(?:return|goto|break|continue)\b', hit[0]):
            break
        start = hit.end()
    found = _run(clean, start, slots, resolve)
    if not found:
        return None
    end, place, address, size, pieces, symbols = found
    base = f'sp{place:X}'
    names = {f'sp{place + k:X}': k for k in range(size)}
    rest = clean[:start] + ' ' * (end - start) + clean[end:]
    # another reader of the data: a global, not a local's values
    if size > LARGEST or any(len(re.findall(rf'\b{re.escape(symbol)}\b', rest[span[0]:span[1]])) for symbol in symbols):
        return None
    if not outer:  # a block's own array: nothing outside the block may read it
        depth, close = 1, head
        while depth and close < span[1]:
            depth += {'{': 1, '}': -1}.get(clean[close], 0)
            close += 1
        outside = _DECLARED.sub('', clean[clean.find('{', *span):head]) + clean[close:span[1]]
        if any(re.search(rf'\b{one}\b', outside) for one in names):
            return None
    data = reader(address, size)
    if data is None or len(data) != size:
        return None
    data = bytes(data)
    body = text[end:span[1]]
    string = _text(data)
    kind = 'char' if string else _element(body, base, pieces, data, big)
    width = 1 if string else _WIDTHS[kind]
    values = f'"{string}"' if string else '{ ' + ', '.join(_values(data, kind, big)) + ' }'
    body = re.sub(rf'\*\({kind} \*\) ?\(\((?:u8|s8) \*\) ?&{base} \+ \((\w+) \* {width}\)\)', rf'{base}[\1]', body)

    def member(hit):
        offset, spelled = names[hit[2]], slots.get(hit[2], 's32')
        if hit[1]:
            return base if not offset else f'((u8 *){base} + {offset:#x})'
        if spelled == kind and offset % width == 0:
            return f'{base}[{offset // width}]'
        spelled = 's32' if spelled.startswith('M2C') else spelled
        return f'(*({spelled} *)((u8 *){base} + {offset:#x}))'
    body = re.sub(rf"(&)?\b({'|'.join(sorted(names, key=len, reverse=True))})\b(?!\[)", member, body)
    declaration = f"{re.match('[ \t]*', clean[start:])[0]}{kind} {base}[{size // width}] = {values};\n"
    before = text[:start]
    if outer:  # where m2c declared it, so the frame keeps its order
        own = re.compile(rf'(?m)^[ \t]*(?:{_KIND}) {base};[^\n]*\n').search(clean, head, start)
        if own:
            before = text[:own.start()] + declaration + text[own.end():start]
            declaration = ''
    opening = clean.find('{', *span)
    head_text = before[:opening]
    declared = _DECLARED.sub(lambda m: '' if m['name'] in names else m[0], before[opening:])
    return head_text + declared + declaration + body + text[span[1]:]


def read(net, proj, fn):
    """{symbol: [address, its bytes as hex]} for the data `fn` copies as IDO copies an initializer, and the symbols inside it
    (no bytes: the first has them); {} when there is none or no way to read. Plain JSON: the skill's judge worker sends it."""
    from ..network import compiler_for
    try:
        asm = dict(fn).get('asm') or ''
        if '%lo(' not in asm or proj['arch'] != 'mips' or not net.is_rom(proj) or not str(
                compiler_for(net.cfg(proj), fn['vram'], fn).get('toolchain') or '').startswith('ido'):
            return {}
        names = {name for name in re.findall(r'%lo\(\s*([A-Za-z_]\w*)\s*\)', asm) if copied_by_ido(asm, name)}
        if not names:
            return {}
        symbols, reader = net.symbols(proj['id']), net.reader(proj, fn)
        own, rename = getattr(reader, 'own_image', None), getattr(net, 'rename_tokens', None)
        out = {}
        for name in sorted(names):
            address = symbols.resolve(name)
            if not isinstance(address, int):
                continue
            values = b''
            for size in (LARGEST, 0x40, 0x10, 8):  # (as much as is mapped: the copy says how much of it counts)
                try:
                    values = reader(address, size) or (own(address, size) if own else None)
                except Exception:  # noqa: BLE001 - an address several overlays cover: no guess
                    values = None
                if values:
                    break
            if not values:
                continue
            out[name] = [address, bytes(values).hex()]
            for offset in range(1, len(values)):
                inside = symbols.by_addr.get(address + offset)
                if inside is not None:
                    out.setdefault(inside.name, [address + offset, ''])
        for name in list(out) if rename else ():
            out.setdefault(rename(proj, name), out[name])
        return out
    except Exception:  # noqa: BLE001 - one more lead, not a step anything waits on
        logging.getLogger('decompdecomp').info('local array initializers failed for %s', dict(fn).get('name'), exc_info=True)
        return {}


def measured(net, proj, fn, source):
    """`variants` for a caller that holds the project."""
    return variants(source, fn['name'], read(net, proj, fn), bool(dict(proj).get('big_endian', True)))
