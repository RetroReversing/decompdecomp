"""Many spellings of one function, compiled in one translation unit: the judge worker's `batch` op (grid.py --batch).

Judging a candidate alone costs a preprocessor, a compiler and an assembler run and a link for one function, a tenth of
a second on an idle machine and a second or more on a busy one. A GBA matcher put up to 60 variants of a function in one
preprocessed file, compiled it once with agbcc and compared each variant's code with the target, about 100 a second.
This does that: each variant is renamed, they compile together through the judge's compile path, and each one's bytes
are compared with the target's with the relocated words blanked.

A SHORTLIST, never a verdict: nothing is linked here, so a variant that calls or reads the wrong symbol is at distance 0
too, and a compiler can write a function differently because of what stands before it in the file. grid.py judges what
this puts first, alone, and only those scores are reported. The judge is not involved in the comparison and is not
changed by it. Nothing is recorded."""
from __future__ import annotations

import difflib
import hashlib
from io import BytesIO
from pathlib import Path

from .app.function_names import _C_TOKEN, canonical_source, rename_identifiers

VARIANTS_PER_UNIT = 60
UNIT_BYTES = 200 * 1024  # under compiler.MAX_SOURCE_BYTES, which the judge's source check holds each compile to


def split(source: str, name: str) -> tuple[str, str] | None:
    """(what stands before the definition of `name`, the definition) when the variant can share a translation unit,
    else None: no definition found, something after it (which every variant would define again), or the function names
    itself in its body (renamed, a recursive call would not compare like the original's)."""
    from decomprepair import csource
    span = csource.find(source, name)
    if span is None:
        return None
    start, end = span
    definition = source[start:end]
    if source[end:].strip() or sum(m[0] == name for m in _C_TOKEN.finditer(definition)) != 1:
        return None
    return source[:start], definition


def units(sources: list[str], name: str):
    """The sources grouped into translation units: (indexes, combined C, their names in it). A variant that can't share
    one comes alone, with no combined C (None)."""
    groups: dict[str, list[tuple[int, str]]] = {}
    for index, source in enumerate(sources):
        parts = split(source, name)
        if parts is None:
            yield [index], None, None
        else:
            groups.setdefault(parts[0], []).append((index, parts[1]))
    for prefix, members in groups.items():
        chunk, size = [], len(prefix.encode())
        for index, definition in members:
            length = len(definition.encode()) + 16
            if chunk and (len(chunk) >= VARIANTS_PER_UNIT or size + length > UNIT_BYTES):
                yield combined(prefix, chunk, name)
                chunk, size = [], len(prefix.encode())
            chunk.append((index, definition))
            size += length
        yield combined(prefix, chunk, name)


def combined(prefix: str, members: list[tuple[int, str]], name: str):
    names = [f"{name}__v{index}" for index, _ in members]
    text = prefix + "\n".join(rename_identifiers(definition, {name: new}) for (_, definition), new in zip(members, names))
    return [index for index, _ in members], text, names


def halfwords(code: bytes, relocated) -> list:
    """`code` as 2-byte units, the 4 bytes at each relocated offset blanked (b'R'): what a link writes there isn't
    compared."""
    units_ = [code[i:i + 2] for i in range(0, len(code), 2)]
    for offset in relocated:
        for index in (offset // 2, offset // 2 + 1):
            if index < len(units_):
                units_[index] = b'R'
    return units_


def distance(mine: list, theirs: list) -> int:
    """How many units of the two differ once aligned (0: the same code, outside what a link fills in). `theirs` is the
    ROM's linked code, which says nothing about where its addresses are, so each blanked unit of `mine` stands for any
    one unit it is aligned against."""
    cost = 0
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, mine, theirs, autojunk=False).get_opcodes():
        if tag != 'equal':
            cost += max(i2 - i1, j2 - j1) - min(mine[i1:i2].count(b'R'), j2 - j1)
    return cost


def functions(obj: bytes, names: list[str]) -> dict:
    """{name: (code, [(offset, type, symbol), ...])} of the named functions of an object, reading its tables once
    (the object holds up to 60 of them)."""
    from elftools.elf.elffile import ELFFile
    from elftools.elf.relocation import RelocationSection
    elf = ELFFile(BytesIO(obj))
    symbols = list(elf.get_section_by_name('.symtab').iter_symbols())
    wanted = set(names)
    spans = {s.name: (s['st_shndx'], s['st_value'] & ~1, s['st_size']) for s in symbols
             if s.name in wanted and s['st_info']['type'] == 'STT_FUNC' and s['st_size']}
    relocations: dict[int, list] = {}
    for section in elf.iter_sections():
        if isinstance(section, RelocationSection):
            relocations.setdefault(section['sh_info'], []).extend(
                (r['r_offset'], r['r_info_type'], symbols[r['r_info_sym']].name) for r in section.iter_relocations())
    data: dict[int, bytes] = {}
    out = {}
    for name, (index, start, size) in spans.items():
        if index not in data:
            data[index] = elf.get_section(index).data()
        out[name] = (data[index][start:start + size],
                     sorted((o - start, kind, symbol) for o, kind, symbol in relocations.get(index, ())
                            if start <= o < start + size))
    return out


def shortlist(net, proj, fn, toolchain: str, flags: list[str], sources: list[str]) -> list[list]:
    """[distance, digest] of each source, in order: how far its bytes are from the target's, and a digest of what it
    compiled to (equal digests are the same function, so one judge call scores them all). [None, None]: it didn't
    compile. [0, None]: it can't share a unit, so it has to be judged alone."""
    from . import asm_allowance
    from .compiler import compile_source
    from .project import compiler_config, place_function

    sources = [canonical_source(fn, source) for source in sources]
    header = net._context(proj["id"], fn["unit"])["header"]
    invocation = compiler_config(Path(proj["root"]), {"compiler": {"toolchain": toolchain, "flags": flags, "timeout": 60}})
    place_function(invocation, {"toolchain": toolchain}, fn["target"])
    invocation.inline_asm = asm_allowance.limit(net, proj, fn)
    target = halfwords(net._target_obj(fn, proj).code, ())
    out: list[list] = [[None, None] for _ in sources]

    def build(indexes, text, names):
        result = compile_source(invocation, header, text)
        # (C that only compiles as C++ would take the unit's other variants with it)
        if not result.ok or result.language == "c++":
            if len(indexes) == 1:
                out[indexes[0]] = [0, None] if result.ok else [None, None]
                return
            half = len(indexes) // 2
            run(indexes[:half])
            run(indexes[half:])
            return
        built = functions(result.obj, names)
        for index, name in zip(indexes, names):
            if name not in built:
                out[index] = [0, None]
                continue
            code, relocations = built[name]
            digest = hashlib.sha1(code + repr(relocations).encode()).hexdigest()[:16]
            out[index] = [distance(halfwords(code, [o for o, _, _ in relocations]), target), digest]

    def run(indexes):
        for members, text, names in units([sources[i] for i in indexes], fn["name"]):
            found = [indexes[i] for i in members]
            if text is None:
                out[found[0]] = [0, None]
            else:
                build(found, text, names)

    run(list(range(len(sources))))
    return out


def report(net, request: dict) -> dict:
    """{"shortlist": [[distance, digest], ...]} for the request's `sources` under its `compiler`, or {"error": ...}."""
    from .hosted_judge import lookup
    found = lookup(net, request)
    if isinstance(found, dict):
        return found
    proj, fn = found
    sources = request.get("sources")
    compiler = request.get("compiler") or {}
    if not isinstance(sources, list) or not all(isinstance(s, str) and s.strip() for s in sources):
        return {"error": "sources must be a list of C sources"}
    if not compiler.get("toolchain"):
        return {"error": "no compiler named"}
    return {"shortlist": shortlist(net, proj, fn, compiler["toolchain"], list(compiler.get("flags") or []), sources)}
