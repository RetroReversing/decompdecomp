"""Turns a big-endian MIPS ECOFF program (IRIX 4) into C that runs on this computer.

IDO 4.1's programs can't go through ido-static-recomp: that reads ELF programs and puts its own C library in place
of the shared one they import, and these are ECOFF, stripped, with IRIX's C library linked into each. So the library
is translated with the rest, and only the system calls are written by hand (runtime.c).

The translation assumes nothing about functions, calls or arguments. All registers live in one structure, every
piece of code is entered by address, and any address that could be jumped to (a branch's, a return's, one held in the
data or made with lui/addiu) is a way in. Values left behind in registers and on the stack are the ones the original
leaves, which SGI's programs sometimes read.
"""
from __future__ import annotations

import struct
from pathlib import Path


class Program:
    """A program, with the shared library it uses if any (its place in memory is fixed, so it is simply more code)."""

    def __init__(self, *files: bytes):
        self.sections = []  # (address, size, bytes), the program's own first
        self.code: dict[int, int] = {}
        self.regions = []  # (first address, end) of each file's code
        for n, data in enumerate(files):
            if data[:2] != b'\x01\x60':
                raise ValueError('not a big-endian MIPS ECOFF program')
            count, = struct.unpack('>H', data[2:4])
            header, = struct.unpack('>H', data[16:18])
            if n == 0:
                self.entry, = struct.unpack('>I', data[36:40])
            code = []
            for i in range(count):
                at = 20 + header + 40 * i
                name = data[at:at + 8].rstrip(b'\0').decode()
                _, address, size, offset = struct.unpack('>4I', data[at + 8:at + 24])
                if name == '.lib' and len(files) == 1:
                    raise ValueError('uses a shared library: give it too')
                if name in ('.comment', 'rsrc', '.lib') or not size:
                    continue
                body = data[offset:offset + size] if offset else b''
                self.sections.append((address, size, body))
                if name in ('.text', '.init'):
                    code.append(address)
                    self.code.update(zip(range(address, address + size, 4), struct.unpack(f'>{size // 4}I', body)))
                    last = address + size
            start, end = min(code), last
            for address in range(start, end, 4):
                self.code.setdefault(address, 0)
            self.regions.append((start, end))
            if n == 0:
                self.data_end = max(address + size for address, size, _ in self.sections)


def signed(value: int) -> int:
    return value - 0x10000 if value & 0x8000 else value


def r(n: int) -> str:
    return f'R({n})' if n else '0u'


LOADS = {32: '(uint32_t)(int8_t)LB', 33: '(uint32_t)(int16_t)LH', 35: 'LW', 36: 'LB', 37: 'LH'}
STORES = {40: 'SB', 41: 'SH', 43: 'SW'}
LARGEST = 1500  # instructions in one C function
PER_FILE = 40000  # and about so many in one C file
COMPARE = {0: '0', 1: 'U', 2: 'a == b', 3: 'U || a == b', 4: 'a < b', 5: 'U || a < b', 6: 'a <= b', 7: 'U || a <= b'}


def branch(word: int):
    """A branch's (condition, likely, link), or None."""
    op, rs, rt = word >> 26, word >> 21 & 31, word >> 16 & 31
    if op in (4, 5, 20, 21):
        return f'{r(rs)} {"==" if op & 1 == 0 else "!="} {r(rt)}', op >= 20, False
    if op in (6, 7, 22, 23):
        return f'(int32_t){r(rs)} {"<=" if op & 1 == 0 else ">"} 0', op >= 20, False
    if op == 1 and rt & ~0x13 == 0:
        return f'(int32_t){r(rs)} {">=" if rt & 1 else "<"} 0', bool(rt & 2), bool(rt & 16)
    if op == 17 and rs == 8:
        return f'{"" if rt & 1 else "!"}s->fcc', bool(rt & 2), False
    return None


def plain(word: int) -> str | None:
    """The C for an instruction that isn't a jump, or None when it isn't one a program uses."""
    op, rs, rt, rd, sa = word >> 26, word >> 21 & 31, word >> 16 & 31, word >> 11 & 31, word >> 6 & 31
    fn, imm = word & 63, signed(word & 0xffff)
    if word == 0:
        return ''
    address = f'{r(rs)} + {imm & 0xffffffff:#x}u'

    def put(n: int, value: str) -> str:
        return f'R({n}) = {value};' if n else f'(void)({value});'

    if op == 0:
        a, b = r(rs), r(rt)
        if fn in (0, 2, 3, 4, 6, 7):
            by = str(sa) if fn < 4 else f'({a} & 31)'
            return put(rd, {0: f'{b} << {by}', 2: f'{b} >> {by}', 3: f'(uint32_t)((int32_t){b} >> {by})'}[fn & 3])
        simple = {32: f'{a} + {b}', 33: f'{a} + {b}', 34: f'{a} - {b}', 35: f'{a} - {b}', 36: f'{a} & {b}',
                  37: f'{a} | {b}', 38: f'{a} ^ {b}', 39: f'~({a} | {b})', 42: f'(int32_t){a} < (int32_t){b}',
                  43: f'{a} < {b}', 16: 's->hi', 18: 's->lo'}
        if fn in simple:
            return put(rd, simple[fn])
        return {17: f's->hi = {a};', 19: f's->lo = {a};',
                24: f'{{ int64_t p = (int64_t)(int32_t){a} * (int32_t){b}; s->lo = p; s->hi = p >> 32; }}',
                25: f'{{ uint64_t p = (uint64_t){a} * {b}; s->lo = p; s->hi = p >> 32; }}',
                26: f'divide(s, {a}, {b});', 27: f'divideu(s, {a}, {b});',
                12: 'syscall_irix(s, m);', 13: f'broke({word >> 6 & 0xfffff});'}.get(fn)
    if op in (8, 9):
        return put(rt, address)
    if op in (10, 11):
        return put(rt, f'(int32_t){r(rs)} < {imm}' if op == 10 else f'{r(rs)} < {imm & 0xffffffff:#x}u')
    if op in (12, 13, 14):
        return put(rt, f'{r(rs)} {"&|^"[op - 12]} {word & 0xffff:#x}u')
    if op == 15:
        return put(rt, f'{(word & 0xffff) << 16:#x}u')
    if op in LOADS:
        return put(rt, f'{LOADS[op]}({address})')
    if op in STORES:
        return f'{STORES[op]}({address}, {r(rt)});'
    if op in (34, 38):
        return put(rt, f'{"lwl" if op == 34 else "lwr"}(m, {address}, {r(rt)})')
    if op in (42, 46):
        return f'{"swl" if op == 42 else "swr"}(m, {address}, {r(rt)});'
    if op == 49:
        return f'F({rt}) = LW({address});'
    if op == 57:
        return f'SW({address}, F({rt}));'
    if op == 53:
        return f'{{ uint32_t a = {address}; F({rt + 1}) = LW(a); F({rt}) = LW(a + 4); }}'
    if op == 61:
        return f'{{ uint32_t a = {address}; SW(a, F({rt + 1})); SW(a + 4, F({rt})); }}'
    if op == 17:
        if rs == 0:
            return put(rt, f'F({rd})')
        if rs == 4:
            return f'F({rd}) = {r(rt)};'
        if rs == 2:
            return put(rt, 's->fcsr' if rd == 31 else '0u')
        if rs == 6:
            return f'set_fcsr(s, {r(rt)});' if rd == 31 else ''
        if rs not in (16, 17, 20):
            return None
        kind = {16: 's', 17: 'd', 20: 'w'}[rs]
        fs, ft, fd = rd, rt, sa
        get = {'s': 'getf', 'd': 'getd', 'w': 'getword'}[kind]
        a, b = f'{get}(s, {fs})', f'{get}(s, {ft})'
        if fn >= 48 and kind != 'w':
            t = 'float' if kind == 's' else 'double'
            return f'{{ {t} a = {a}, b = {b}; s->fcc = {COMPARE[fn & 7].replace("U", "(a != a || b != b)")}; }}'
        to = {'s': 'putf', 'd': 'putd'}.get(kind)
        if kind != 'w' and fn < 8:
            if fn == 6:
                return f'F({fd}) = F({fs});' + (f' F({fd + 1}) = F({fs + 1});' if kind == 'd' else '')
            if fn in (5, 7):
                bit = '& 0x7fffffffu' if fn == 5 else '^ 0x80000000u'
                high = 1 if kind == 'd' else 0
                return (f'F({fd}) = F({fs}); ' if high else '') + f'F({fd + high}) = F({fs + high}) {bit};'
            value = {0: f'{a} + {b}', 1: f'{a} - {b}', 2: f'{a} * {b}', 3: f'{a} / {b}'}.get(fn)
            if value is None:
                value = f'sqrt{"f" if kind == "s" else ""}({a})'
            return f'{to}(s, {fd}, {value});'
        if kind != 'w' and fn in (12, 13, 14, 15):
            return f'F({fd}) = to_word({a}, {(fn - 12 + 0) % 4});'
        if fn == 36 and kind != 'w':
            return f'F({fd}) = to_word({a}, s->fcsr & 3);'
        if fn == 32 and kind != 's':
            return f'putf(s, {fd}, (float){a});'
        if fn == 33 and kind != 'd':
            return f'putd(s, {fd}, (double){a});'
    return None


def piece(code: dict[int, int], low: int, high: int, ways: set[int], local: set[int]) -> list[str]:
    """The C function of the code from low to high, which can be entered at any address of `ways`."""
    lines = [f'uint32_t f_{low:x}(struct Cpu* restrict s, uint8_t* restrict m, uint32_t pc) {{']
    marked = ways | local  # what gets a label
    lines.append(' enter: switch (pc) {')
    lines += [f'  case {a:#x}: goto L{a:x};' for a in sorted(ways)]
    lines.append(f'  default: if (pc - {low:#x}u < {high - low:#x}u) lost(pc); return pc;\n }}')

    def go(target: int) -> str:
        if low <= target < high:
            marked.add(target)
            return f'goto L{target:x};'
        return f'return {target:#x}u;'

    body = []
    for at in range(low, high, 4):
        word = code[at]
        op, fn = word >> 26, word & 63
        jump = branch(word) or op in (2, 3) or op == 0 and fn in (8, 9)
        text = []
        if not jump:
            line = plain(word)
            text.append(f'unknown({at:#x}u);' if line is None else line)
        else:
            after = code.get(at + 4, 0)
            slot = plain(after)
            if slot is None or branch(after) or after >> 26 in (2, 3):
                slot = f'unknown({at + 4:#x}u);'
            if b := branch(word):
                condition, likely, link = b
                target = go(at + 4 + signed(word & 0xffff) * 4)
                ra = f'R(31) = {at + 8:#x}u; ' if link else ''
                if link:
                    t = at + 4 + signed(word & 0xffff) * 4
                    text.append(f'{{ int c = {condition}; {ra}{slot} if (c) CALL({t:#x}u, {at + 8:#x}u); }} '
                                + go(at + 8))
                elif likely:
                    text.append(f'if ({condition}) {{ {slot} {target} }} {go(at + 8)}')
                else:
                    text.append(f'{{ int c = {condition}; {slot} if (c) {target} }} {go(at + 8)}')
            elif op in (2, 3):
                target = at + 4 & 0xf0000000 | (word & 0x3ffffff) << 2
                if op == 2:
                    text.append(f'{slot} {go(target)}')
                elif target not in code:
                    text.append(f'unknown({at:#x}u);')
                else:
                    text.append(f'R(31) = {at + 8:#x}u; {slot} CALL_F(f_{target:x}, {target:#x}u, {at + 8:#x}u); '
                                + go(at + 8))
            else:
                source, dest = word >> 21 & 31, word >> 11 & 31
                if fn == 8:
                    text.append(f'pc = {r(source)}; {slot} ' + ('return pc;' if source == 31 else 'goto enter;'))
                else:
                    text.append(f'{{ uint32_t t = {r(source)}; R({dest}) = {at + 8:#x}u; {slot} '
                                f'CALL(t, {at + 8:#x}u); }} ' + go(at + 8))
        body.append((at, ' '.join(text)))
    for at, text in body:
        if at in marked:
            lines.append(f'L{at:x}: {text or ";"}')
        elif text:
            lines.append(' ' + text)
    lines.append(f' return {high:#x}u;\n}}')
    return lines


def translate(program: Program, parts: int) -> list[str]:
    code, inside = program.code, program.code.__contains__
    starts = {program.entry, *(start for start, _ in program.regions)}
    labels: set[int] = set()  # addresses something may jump to that isn't seen here
    local: set[int] = set()  # branches' targets
    for _, _, body in program.sections:
        labels.update(word for word, in struct.iter_unpack('>I', body[:len(body) & ~3]) if inside(word))
    lui: dict[int, tuple[int, int]] = {}
    for at in sorted(code):
        word = code[at]
        op, rs, rt = word >> 26, word >> 21 & 31, word >> 16 & 31
        if op == 15:
            lui[rt] = at, (word & 0xffff) << 16
        elif op in (8, 9, 13) and rs in lui and at - lui[rs][0] < 256:
            labels.add(lui[rs][1] + (signed(word & 0xffff) if op != 13 else word & 0xffff))
        if op in (2, 3):
            (starts if op == 3 else labels).add(at + 4 & 0xf0000000 | (word & 0x3ffffff) << 2)
        if op == 3 or op == 0 and word & 63 == 9:
            labels.add(at + 8)
        elif branch(word):
            local.update((at + 4 + signed(word & 0xffff) * 4, at + 8))
    starts, labels, local = (set(filter(inside, some)) for some in (starts, labels, local))
    ends = {end for _, end in program.regions}
    # A piece may start anywhere: a huge function is cut up, as clang's time grows with the square of its size.
    cuts = sorted(starts | ends)
    for low, high in zip(cuts, cuts[1:]):
        if low not in ends:
            starts.update(range(low + LARGEST * 4, high - LARGEST, LARGEST * 4))
    cuts = sorted(starts | ends)
    bounds = [(low, high) for low, high in zip(cuts, cuts[1:]) if low not in ends or inside(low)]

    out: list[list[str]] = [[] for _ in range(parts)]
    owner = {a: low for low, high in bounds for a in range(low, high, 4)}
    ways: dict[int, set[int]] = {low: {low} for low, _ in bounds}
    for a in labels:
        ways[owner[a]].add(a)
    # A branch out of its own piece (or falling off its end) enters another one by address.
    for at, word in code.items():
        if branch(word):
            for target in (at + 4 + signed(word & 0xffff) * 4, at + 8):
                if inside(target) and owner[target] != owner[at]:
                    ways[owner[target]].add(target)

    total = 0
    for low, high in bounds:
        lines = piece(code, low, high, ways[low], {a for a in range(low, high, 4) if a in local})
        out[min(parts - 1, total * parts // len(code))] += lines
        total += (high - low) // 4

    declare = [f'uint32_t f_{low:x}(struct Cpu* restrict s, uint8_t* restrict m, uint32_t pc);' for low, _ in bounds]
    table = ['const struct Piece pieces[] = {', *(f'{{{low:#x}u, f_{low:x}}},' for low, _ in bounds), '};',
             f'const uint32_t piece_count = {len(bounds)};', f'const uint32_t entry_point = {program.entry:#x}u;',
             'const struct Section sections[] = {']
    images = []
    offset = 0
    for i, (address, size, body) in enumerate(program.sections):
        if body:
            images.append(f'extern const uint8_t image_{i}[];\n__asm__(".section __DATA,__const\\n.globl _image_{i}\\n'
                          f'_image_{i}: .incbin \\"" IMAGE "\\", {offset}, {len(body)}\\n");')
            offset += len(body)
        table.append(f'{{{address:#x}u, {size:#x}u, {f"image_{i}" if body else "0"}}},')
    table += ['};', f'const uint32_t section_count = {len(program.sections)};',
              f'const uint32_t data_end = {program.data_end:#x}u;']
    head = ['#include "runtime.h"', *declare]
    return ['\n'.join([*head, *(images + table if i == 0 else []), *part, '']) for i, part in enumerate(out)]


def write_sources(program: Path, library: Path | None, folder: Path) -> list[Path]:
    """The C of a program, written in `folder`: files to compile with IMAGE defined as the quoted path of image.bin
    there, and to link with runtime.c."""
    loaded = Program(*(path.read_bytes() for path in (program, library) if path))
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'image.bin').write_bytes(b''.join(body for _, _, body in loaded.sections))
    files = []
    for i, text in enumerate(translate(loaded, len(loaded.code) // PER_FILE + 1)):
        files.append(folder / f'part{i}.c')
        files[-1].write_text(text)
    return files
