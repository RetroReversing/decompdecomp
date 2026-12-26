"""Declare the locals the compiler spilled in the order of the target's stack slots.

GCC 2.x gives a local that found no register a stack slot in the order of its pseudo register's number, which for plain
locals is the order of their declarations. A tile-map drawer of 1,108 instructions kept eight locals on the stack; every
instruction was right and 22 loads and stores named another slot (337 -> 0 with two other edits). The diff says which slot
should be which, but neither the C nor the listing says which local owns a slot, and there are too many orders to try.

The compiler does say it, in its debug information: compiled once more with `-g`, each local's symbol carries its register
or its place in the frame (SN's COFF `.def` lines in the assembly, KMC's DWARF 1 `.debug` section in the object). The
debug build is only read when it loads and stores the same stack slots as the ordinary build (`-g` fills the return's delay
slot otherwise in KMC GCC). No verdict comes from here:
the child is judged like any other.

GCC 2.x under SN and KMC only: IDO gives every local a home by its place, which the repair library's own families read
from the C alone, and the other GCC packs' debug formats have not been needed yet (ROADMAP.md)."""
from __future__ import annotations

import io
import re
import struct
import tempfile
from pathlib import Path

FAMILY = 'spilled_locals_in_slot_order'
FAMILIES = (FAMILY,)
TOOLCHAINS = ('sn-n64-2', 'gcc-2.7.2-kmc')
_SLOT = re.compile(r'\b[ls][a-z]+\d?\s+\$\w+,\s*(0x[0-9a-fA-F]+|\d+)\(\$(?:sp|fp)\)')
_DEF = re.compile(r'^\s*\.def\s+(\w+);\s*\.val\s+(-?\d+);\s*\.scl\s+1;', re.M)
_FRAME = re.compile(r'^\s*(?:subu|addiu|addu)\s+\$(?:sp|29),\s*\$(?:sp|29),\s*(-?(?:0x[0-9a-fA-F]+|\d+))', re.M)
# one plain local on its own line: no initialiser, no comma, no array (an array has a place of its own, never a spill's)
_LOCAL = re.compile(r'[ \t]*(?:(?:unsigned|signed|const|volatile|struct|union|enum|register)\s+)*[A-Za-z_]\w*'
                    r'(?:\s+|\s*\*[\s*]*)(?P<name>[A-Za-z_]\w*)[ \t]*;[ \t]*$')


def moved(rows) -> dict[int, int]:
    """{the candidate's stack offset: the target's} from the rows whose only difference is the slot; {} when two rows
    disagree (the slots are not simply renamed)."""
    slots = {}
    for row in rows:
        if len(row) != 3 or row[0] == ' ':
            continue
        wanted, got = (_SLOT.search(text) for text in row[1:])
        if not wanted or not got or row[1][:wanted.start(1)] != row[2][:got.start(1)]:
            continue  # (another register too: a saved register's own slot, say)
        pair = int(got[1], 0), int(wanted[1], 0)
        if slots.setdefault(*pair) != pair[1]:
            return {}
    return slots if len(set(slots.values())) == len(slots) else {}


def from_assembly(text, name) -> dict[str, int]:
    """{local: offset from $sp} from SN's `.def` lines for the function `name`, whose values count from the frame's top."""
    begun = re.search(rf'^{re.escape(name)}:', text, re.M)
    if begun is None:
        return {}
    ended = re.search(rf'^\s*\.end\s+{re.escape(name)}\b', text[begun.end():], re.M)
    body = text[begun.end():begun.end() + ended.start()] if ended else text[begun.end():]
    frame = _FRAME.search(body)
    if frame is None:
        return {}
    return _single((m[1], int(m[2]) + abs(int(frame[1], 0))) for m in _DEF.finditer(body))


def from_dwarf(data, name, order='>') -> dict[str, int]:
    """{local: offset from $sp} from a DWARF 1 `.debug` section: the locals after the subprogram `name` whose location is
    a register (29, the stack pointer) plus a constant."""
    found, inside, at = [], False, 0
    while at + 4 <= len(data):
        length, = struct.unpack_from(order + 'I', data, at)
        if length < 8:
            at += max(length, 4)
            continue
        entry = data[at:at + length]
        tag, = struct.unpack_from(order + 'H', entry, 4)
        values = _attributes(entry, order)
        label = values.get(0x38, b'').decode('latin-1')
        if tag in (0x06, 0x14):  # a global or a static function
            inside = label == name
        elif tag == 0x0C and inside:  # a local variable
            place = values.get(0x23, b'')
            if len(place) == 11 and place[0] == 2 and place[5] == 4 and place[10] == 7:  # base register, constant, add
                register, offset = struct.unpack(order + 'I', place[1:5])[0], struct.unpack(order + 'i', place[6:10])[0]
                if register == 29:
                    found.append((label, offset))
        at += length
    return _single(found)


def _attributes(entry, order):
    values, at = {}, 6
    while at + 2 <= len(entry):
        code, = struct.unpack_from(order + 'H', entry, at)
        at += 2
        form = code & 15
        if form in (1, 2, 6):
            size = 4
        elif form in (5, 7):
            size = 2 if form == 5 else 8
        elif form == 3:
            size, at = struct.unpack_from(order + 'H', entry, at)[0], at + 2
        elif form == 4:
            size, at = struct.unpack_from(order + 'I', entry, at)[0], at + 4
        elif form == 8:
            size = entry.index(b'\0', at) - at + 1
        else:
            break
        values[code] = entry[at:at + size].rstrip(b'\0') if form == 8 else entry[at:at + size]
        at += size
    return values


def _single(pairs) -> dict[str, int]:
    """The locals one name owns: a name declared in two blocks is two locals, and which is which can't be told."""
    seen = {}
    for name, offset in pairs:
        seen.setdefault(name, []).append(offset)
    return {name: offsets[0] for name, offsets in seen.items() if len(offsets) == 1}


def owners(profile, header, source, name) -> dict[str, int]:
    """{local: offset from $sp} as the compiler of `profile` places them, or {} when it can't be told. Two compiles."""
    if not covers(profile):
        return {}
    from elftools.elf.elffile import ELFFile

    from .. import compiler, project
    flags = list(profile.get('flags') or [])
    listings, objects = [], []

    def sink(work):
        listings.extend(p.read_text(errors='replace') for p in Path(work).rglob('*.s') if p.is_file())
    with tempfile.TemporaryDirectory(prefix='decomp-spill-') as folder:
        for extra in ([], ['-g']):
            config = project.compiler_config(Path(folder), {'compiler': {**profile, 'flags': flags + extra}})
            with compiler.capture_artifacts(sink if extra else lambda work: None):
                result = compiler.compile_source(config, header, source)
            if not result.ok:
                return {}
            objects.append(ELFFile(io.BytesIO(result.obj)))
    order = '<' if objects[1].little_endian else '>'
    plain, debug = (_stack_accesses(o, order) for o in objects)
    if not plain or plain != debug:
        return {}
    dwarf = objects[1].get_section_by_name('.debug')
    if dwarf is not None:
        return from_dwarf(dwarf.data(), name, order)
    return next(filter(None, (from_assembly(text, name) for text in listings)), {})


def _stack_accesses(elf, order) -> list[int]:
    """The MIPS loads and stores through $sp or $fp in the object's code, in order."""
    text = elf.get_section_by_name('.text')
    data = text.data() if text is not None else b''
    words = struct.unpack(f'{order}{len(data) // 4}I', data[:len(data) // 4 * 4])
    return [word for word in words if word >> 26 >= 0x20 and word >> 21 & 31 in (29, 30)]


def reorder(source, name, places, slots) -> str | None:
    """`source` with the spilled locals' declarations in the order of the slots the target gives them: the lines that
    hold one now are filled again in that order, so no other declaration moves. None when nothing changes."""
    from ..forks.csource import _blank, find
    span = find(source, name)
    if span is None:
        return None
    clean = _blank(source)
    opening = clean.find('{', *span)
    if opening < 0:
        return None
    held, at = [], clean.find('\n', opening) + 1
    while 0 < at < span[1]:
        end = clean.find('\n', at)
        end = span[1] if end < 0 else end
        line = clean[at:end]
        declared = _LOCAL.match(line)
        if line.strip() and declared is None and not line.rstrip().endswith(';'):
            break
        if declared and declared['name'] in places and not re.match(r'\s*(?:return|goto)\b', line):
            held.append((at, end, declared['name']))
        elif line.strip() and declared is None and '=' not in line and '(' in line:
            break  # the first statement
        at = end + 1
    wanted = sorted(held, key=lambda one: slots.get(places[one[2]], places[one[2]]))
    if wanted == held:
        return None
    out = source
    for (start, end, _), (a, b, _) in reversed(list(zip(held, wanted, strict=True))):
        out = out[:start] + source[a:b] + out[end:]
    return out


def variants(source, name, header, profile, rows, arch='mips') -> list[tuple[str, str]]:
    """[(family, child)], at most one; compiles only when at least two slots are exchanged in the judge's `rows`."""
    slots = moved(rows) if arch == 'mips' else {}
    if sum(got != wanted for got, wanted in slots.items()) < 2:
        return []
    try:
        places = owners(profile, header, source, name)
    except Exception:  # noqa: BLE001 - one more lead: a compiler that isn't installed or an odd object ends no search
        import logging
        logging.getLogger('decompdecomp').info("spilled locals of %s can't be read", name, exc_info=True)
        return []
    child = reorder(source, name, places, slots) if places else None
    return [(FAMILY, child)] if child else []


def covers(profile) -> bool:
    return str(profile.get('toolchain') or '').startswith(TOOLCHAINS)


def measured(net, proj, fn, source) -> list[tuple[str, str]]:
    """`proposals` for a caller without the diff of `source`: made here, by the compile the judge keeps anyway."""
    from ..network import compiler_for
    try:
        if proj['arch'] != 'mips' or not covers(compiler_for(net.cfg(proj), fn['vram'], fn)):
            return []
        result = net._compile(proj, (net._context(proj['id'], fn['unit']) or {'header': ''})['header'], source, fn)
        candidate, verdict, _ = net._evaluate(fn, proj, result.obj) if result.ok else (None, None, None)
        rows = net._score_candidate(fn, proj, candidate, verdict).rows if candidate is not None else ()
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger('decompdecomp').info('spill slots had no diff for %s', fn['name'], exc_info=True)
        return []
    return proposals(net, proj, fn, source, rows)


def proposals(net, proj, fn, source, rows) -> list[tuple[str, str]]:
    """`variants` for a caller that holds the project; never raises (one more lead, not a step anything waits on)."""
    from ..network import compiler_for
    try:
        profile = dict(compiler_for(net.cfg(proj), fn['vram'], fn))
        if isinstance(profile.get('flags'), str):
            profile['flags'] = profile['flags'].split()
        header = (net._context(proj['id'], fn['unit']) or {'header': ''})['header']
        return variants(source, fn['name'], header, profile, rows, proj['arch'])
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger('decompdecomp').info('spill slots failed for %s', fn['name'], exc_info=True)
        return []
