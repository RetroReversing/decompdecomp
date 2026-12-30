"""A compiled object's function placed where the game has it, for arch/mips_run.py: its calls and symbols resolved,
its own constants and jump tables beside it."""
from __future__ import annotations

import io
import re

from elftools.common.exceptions import ELFError
from elftools.elf.elffile import ELFFile

from .mips_run import DATA, M32, Program, Unsupported

_AUTO = re.compile(r'^(?:D|func|jtbl)_(?:\w+?_)?(80[0-9A-Fa-f]{6})(?:_\w+)?$')
_DATA = ('.rodata', '.data', '.bss', '.sdata', '.sbss', '.lit4', '.lit8')


def load(data: bytes, name: str, vram: int, resolve, gp: int = 0) -> Program:
    """`resolve(symbol) -> address | None`. Unsupported when the object lacks the function or names something unknown."""
    try:
        elf = ELFFile(io.BytesIO(data))
        return _load(elf, name, vram, resolve, gp)
    except ELFError as error:
        raise Unsupported(f'not an object to read: {error}') from None


def _load(elf, name, vram, resolve, gp) -> Program:
    big = not elf.little_endian
    order = 'big' if big else 'little'
    symtab = elf.get_section_by_name('.symtab')
    if symtab is None:
        raise Unsupported('no symbols')
    symbols = list(symtab.iter_symbols())
    index = next((s['st_shndx'] for s in symbols
                  if s.name == name and isinstance(s['st_shndx'], int) and elf.get_section(s['st_shndx']).name.startswith('.text')), None)
    if index is None:
        raise Unsupported('the function is not in the object')
    text = elf.get_section(index)
    start = next(s['st_value'] for s in symbols if s.name == name and s['st_shndx'] == index)
    size = next(s['st_size'] for s in symbols if s.name == name and s['st_shndx'] == index)
    later = [s['st_value'] for s in symbols if s['st_shndx'] == index and s['st_value'] > start
             and s['st_info']['type'] == 'STT_FUNC']
    end = min([start + size] if size else later + [text['sh_size']])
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
            _patch_code(program, [(r['r_offset'] - start, r['r_info_type'], r['r_info_sym']) for r in section.iter_relocations()
                                  if start <= r['r_offset'] < end], symbols, index, start, vram, address)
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


def _patch_code(program, relocs, symbols, index, start, vram, address):
    words, highs = program.words, []
    # in the table's own order: the assembler writes each HI16 before its LO16 there, whatever their offsets (a `lui`
    # in a loop's delay slot belongs to the low half at the loop's head)
    for offset, kind, k in relocs:
        i = offset // 4
        word = words[i]
        symbol = symbols[k]
        local = symbol['st_shndx'] == index and symbol['st_info']['type'] == 'STT_SECTION'
        if kind == 4:  # R_MIPS_26
            addend = (word & 0x3ffffff) << 2
            to = vram + addend - start if local else address(k) + addend
            program.calls[i] = to & M32
        elif kind == 5:  # HI16: its value waits for the LO16
            highs.append((i, k))
        elif kind == 6:  # LO16
            low = word & 0xffff
            low -= 0x10000 if low & 0x8000 else 0
            base = address(k)
            value = base + low
            # (only the high halves of this symbol are waiting for it: a compiler puts another symbol's lui between a
            # lui and its low half, and pairing those moved the first symbol to the second's address)
            for h, of in highs:
                if of == k:
                    value = base + ((words[h] & 0xffff) << 16) + low
                    words[h] = words[h] & 0xffff0000 | ((value + 0x8000) >> 16) & 0xffff
            highs = [(h, of) for h, of in highs if of != k]
            words[i] = word & 0xffff0000 | value & 0xffff
        elif kind in (7, 8):  # GPREL16, LITERAL: an offset from $gp
            low = word & 0xffff
            low -= 0x10000 if low & 0x8000 else 0
            value = address(k) + low - program.gp
            if not -0x8000 <= value < 0x8000:
                raise Unsupported('a small-data reference out of reach of $gp')
            words[i] = word & 0xffff0000 | value & 0xffff
        elif kind:
            raise Unsupported(f'relocation type {kind}')
    if highs:
        raise Unsupported('a high half without its low half')
