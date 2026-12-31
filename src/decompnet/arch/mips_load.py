"""A compiled object's function placed where the game has it, for arch/mips_run.py: its calls and symbols resolved, and
its own strings, tables, constants and statics at the addresses the game has them.

A compiler puts a string or a table the source spells out into the object, where the target's code names the game's copy,
so the matching source itself seemed to pass another argument. Each such datum is looked up where the target's code points:
the address whose bytes are the same, or, for one with nothing to compare (.bss), the address the same instruction of the
target names. One that differs from the game's stays in the object, which is a difference; one that neither can place is
no verdict.
"""
from __future__ import annotations

import difflib
import functools
import io
import re

from elftools.common.exceptions import ELFError
from elftools.elf.elffile import ELFFile

from .mips_run import DATA, M32, Program, Unsupported

_AUTO = re.compile(r'^(?:D|func|jtbl)_(?:\w+?_)?(80[0-9A-Fa-f]{6})(?:_\w+)?$')
_CONSTANTS = ('.rodata', '.rdata', '.lit4', '.lit8')
_DATA = (*_CONSTANTS, '.data', '.bss', '.sdata', '.sbss')


def load(data: bytes, name: str, vram: int, resolve, gp: int = 0, game=None) -> Program:
    """`resolve(symbol) -> address | None`. `game`: (the target's words, {instruction: the address it refers to},
    rom(address, size) -> bytes | None), to place the object's own data; without it that stays out of the game's way.
    Unsupported when the object lacks the function or names something unknown."""
    try:
        elf = ELFFile(io.BytesIO(data))
        return _load(elf, name, vram, resolve, gp, game)
    except ELFError as error:
        raise Unsupported(f'not an object to read: {error}') from None


def _load(elf, name, vram, resolve, gp, game) -> Program:
    big = not elf.little_endian
    order = 'big' if big else 'little'
    symtab = elf.get_section_by_name('.symtab')
    if symtab is None:
        raise Unsupported('no symbols')
    symbols = list(symtab.iter_symbols())
    from ..elfobj import _function_symbols  # (elfobj reads this package's relocations: not at import)

    found = _function_symbols(elf).get(name)  # (as the judge and the listing find it, under an older name too)
    if found is None or not elf.get_section(found[0]).name.startswith('.text'):
        raise Unsupported('the function is not in the object')
    index, start, size = found
    text = elf.get_section(index)
    end = start + size
    code = text.data()[start:end]
    words = [int.from_bytes(code[i:i + 4], order) for i in range(0, len(code) - 3, 4)]
    program = Program(words, vram, big, gp=gp)
    bases, at = {}, DATA
    for n, section in enumerate(elf.iter_sections()):
        if section.name.startswith(_DATA) and section['sh_type'] in ('SHT_PROGBITS', 'SHT_NOBITS'):
            bases[n] = at
            raw = section.data() if section['sh_type'] == 'SHT_PROGBITS' else bytes(section['sh_size'])
            program.data.update(zip(range(at, at + len(raw)), raw))
            at += (len(raw) + 31) & ~15

    def address(k):
        symbol = symbols[k]
        shndx = symbol['st_shndx']
        if shndx == index:
            return vram + symbol['st_value'] - start
        if isinstance(shndx, int) and shndx in bases:
            return bases[shndx] + symbol['st_value']
        label = symbol.name or (elf.get_section(shndx).name if isinstance(shndx, int) else '')
        found = resolve(label)
        if found is None and (auto := _AUTO.match(label)):
            found = int(auto[1], 16)
        if found is None:
            raise Unsupported(f'unknown symbol {label}')
        return found

    for section in elf.iter_sections():
        if section['sh_type'] != 'SHT_REL':
            continue
        target = section['sh_info']
        if target == index:
            place = game and functools.partial(_place, elf, symbols, bases, resolve, words[:], game)
            _patch_code(program, [(r['r_offset'] - start, r['r_info_type'], r['r_info_sym']) for r in section.iter_relocations()
                                  if start <= r['r_offset'] < end], symbols, index, start, vram, address, place)
        elif target in bases:
            for r in section.iter_relocations():
                if r['r_info_type'] != 2:  # R_MIPS_32: a jump table's entries, a pointer in data
                    continue
                at = bases[target] + r['r_offset']
                held = int.from_bytes(bytes(program.data[at + j] for j in range(4)), order)
                symbol = symbols[r['r_info_sym']]
                if symbol['st_shndx'] == index and symbol['st_info']['type'] == 'STT_SECTION':
                    value = vram + held - start  # (the addend is an offset into all the file's code)
                else:
                    value = address(r['r_info_sym']) + held
                program.data.update((at + j, b) for j, b in enumerate((value & M32).to_bytes(4, order)))
    return program


def _patch_code(program, relocs, symbols, index, start, vram, address, place=None):
    """`place(references) -> {instruction: address}`: where the game has the data some of them name."""
    words, highs, last, refs = program.words, [], {}, []
    # in the table's own order: the assembler writes each HI16 before its LO16 there, whatever their offsets (a `lui`
    # in a loop's delay slot belongs to the low half at the loop's head)
    for offset, kind, k in relocs:
        i = offset // 4
        word = words[i]
        low = word & 0xffff
        low -= 0x10000 if low & 0x8000 else 0
        if kind == 4:  # R_MIPS_26
            addend = (word & 0x3ffffff) << 2
            local = symbols[k]['st_shndx'] == index and symbols[k]['st_info']['type'] == 'STT_SECTION'
            # a static function beside this one (not a jump of its own): the run has no address or body for it
            if local and not (addend == start if word >> 26 == 3 else start <= addend < start + 4 * len(words)):
                raise Unsupported('calls a function of its own')
            program.calls[i] = (vram + addend - start if local else address(k) + addend) & M32
        elif kind == 5:  # HI16: its value waits for the LO16
            highs.append((i, k))
        elif kind == 6:  # LO16
            # (only the high halves of this symbol are waiting for it: a compiler puts another symbol's lui between a
            # lui and its low half, and pairing those moved the first symbol to the second's address)
            waiting = [h for h, of in highs if of == k]
            if waiting:
                last[k] = (words[waiting[-1]] & 0xffff) << 16, waiting
                highs = [(h, of) for h, of in highs if of != k]
            high, shared = last.get(k, (0, []))
            refs.append((i, k, high + low, shared))
        elif kind in (7, 8):  # GPREL16, LITERAL: an offset from $gp
            refs.append((i, k, low, None))
        elif kind:
            raise Unsupported(f'relocation type {kind}')
    if highs:
        raise Unsupported('a high half without its low half')
    placed = place(refs) if place else {}
    halves: dict = {}
    for i, k, addend, shared in refs:
        value = placed[i] if i in placed else address(k) + addend
        if shared is None:
            value -= program.gp
            if not -0x8000 <= value < 0x8000:
                raise Unsupported('a small-data reference out of reach of $gp')
        else:
            high = (value + 0x8000 >> 16) & 0xffff
            for h in shared:
                if halves.setdefault(h, high) != high:
                    raise Unsupported('two data in two places share one high half')
                words[h] = words[h] & 0xffff0000 | high
        words[i] = words[i] & 0xffff0000 | value & 0xffff


_WIDTHS = {32: 1, 36: 1, 40: 1, 33: 2, 37: 2, 41: 2, 35: 4, 43: 4, 49: 4, 57: 4, 53: 8, 61: 8}


def _place(elf, symbols, bases, resolve, words, game, refs) -> dict:
    """{instruction: the game's address} for the references to the object's own data (see the module docstring)."""
    uses: dict = {}  # {(section, offset): [(instruction, the address its symbol is known by)]}
    for i, k, addend, _ in refs:
        symbol = symbols[k]
        shndx = symbol['st_shndx']
        if shndx in bases:
            named = symbol['st_info']['type'] != 'STT_SECTION' and symbol.name
            known = resolve(symbol.name) if named else None
            uses.setdefault((shndx, symbol['st_value'] + addend), []).append((i, known and known + addend))
    if not uses:
        return {}
    theirs, addresses, rom = game

    def keys(code, at):  # an instruction without the address in it
        return [w >> 26 if w >> 26 in (2, 3) else w >> 16 if i in at or w >> 26 == 15 else w for i, w in enumerate(code)]

    paired = difflib.SequenceMatcher(None, keys(words, {i for i, _, _, _ in refs}), keys(theirs, addresses),
                                     autojunk=False)
    aligned = {a + n: b + n for a, b, size in paired.get_matching_blocks() for n in range(size)}
    anywhere = sorted(set(addresses.values()))
    out = {}
    for (shndx, offset), used in uses.items():
        section = elf.get_section(shndx)
        relocated = elf.get_section_by_name('.rel' + section.name)
        width = max(_WIDTHS.get(words[i] >> 26, 0) for i, _ in used)
        after = [o for n, o in uses if n == shndx and o > offset]
        end = min([*after, section['sh_size']])
        if any(words[i] >> 26 in (49, 53) for i, _ in used):  # (a float constant is what the load reads: what follows
            end = min(end, offset + width)                    # it may be another function's)
        held = [r for r in relocated.iter_relocations() if offset <= r['r_offset'] < end] if relocated else []
        start = min((r['r_offset'] for r in held), default=end)
        if held and start == offset:
            pointees = [symbols[r['r_info_sym']]['st_shndx'] for r in held]
            if all(isinstance(to, int) and elf.get_section(to).name.startswith('.text') for to in pointees):
                continue  # a jump table: the function reads its own, and the target the game's
            raise Unsupported('data of its own that holds addresses')
        end = start  # (another function's jump table may follow)
        raw = section.data()[offset:end] if section['sh_type'] == 'SHT_PROGBITS' else b''
        text = raw.rstrip(b'\0')
        content = raw[:max(width, len(text) + 1)]
        near = [known for _, known in used if known is not None]
        near += [addresses[aligned[i]] for i, _ in used if aligned.get(i) in addresses]
        if not text:  # nothing to look for: where the same instruction of the target points
            if not near:
                raise Unsupported('a variable of its own that nothing places')
            # (a constant of zero may still differ from the game's; a variable's first value is not the run's)
            constant = section.name.startswith(_CONSTANTS)
            found = near[0] if not constant or rom(near[0], len(content)) in (None, content) else None
        else:
            found = next((a for a in [*near, *anywhere] if rom(a, len(content)) == content), None)
        if found is not None:
            out.update((i, found) for i, _ in used)
        elif text and (not near or rom(near[0], len(content)) is None):
            raise Unsupported('data of its own that nothing places')
    return out
