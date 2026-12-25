"""The GBA SDK's functions in a game, told by their bytes, without anybody having the SDK.

A game links Nintendo's AGB SDK (the BIOS call stubs, the backup memory and infrared libraries, the music player) and
its compiler's runtime, and a split lists them all as sub_08020D74. sdk_signatures.tsv, made from the user's own SDK by
tools/gba_sdk_signatures.py, holds each function's fingerprint: hashes, sizes, names and libraries, no code.

What a match proves (`identify`): every byte of the function is the library's, except the fields a linker writes, which
are cleared in the digest. Those are known from the library itself (its relocations), never guessed from the game, and
each is checked for what a linker would have left there: a `bl` stays a `bl`, a pool word holds an address of the
console's memory, and two fields that name one symbol lead to one address, addends included. So the game's bytes are
what linking the library's function gives, for some place of each symbol it names.

Three kinds, as on the N64:
- hand-written assembly with no such field (`swi 11; bx lr`): the exact body, SDK assembly;
- functions the SDK's makers compiled from C, and assembly with linked fields: library code found by detection, set
  aside by the project's library setting (`from_c`), and never called an exact body;
- the compiler's runtime: libgcc.py's divisions and __muldi3, the `_call_via_rN` thunks (split.call_via), and what agbcc's own
  libgcc.a and libc.a have.

What a function's own bytes can't tell, its place can (`placed`). `bx lr` is an empty function too, and the EEPROM and
Flash libraries share a timer interrupt; but a linker keeps an object whole, so where one function of an object is
proven and every byte of the whole object lies around it, the others are that object's (the table's `object` lines).
And the divisions call one routine of a known name, __div0.

Two third-party sound libraries whose source is published are told the same way, by what of them is assembly and so has
the same bytes in every game: Krawall's mixer and all of Maxmod (third_party_signatures.tsv). GAX was never published:
its functions, C included, have the names community decompilations gave them (gax_signatures.tsv), and a body is in that
table only if games that carry GAX's version text have it and no other game does. Which other libraries a game links is
known only from their text (third_party.py).
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from ...arch.arm import arm_b_dest, thumb_bl_dest
from . import libgcc

TABLE = Path(__file__).with_name("sdk_signatures.tsv")
# the same for third-party libraries whose source is published (tools/gba_third_party_signatures.py)
THIRD_PARTY_TABLE = Path(__file__).with_name("third_party_signatures.tsv")
# the same for GAX, which nobody published: names from community decompilations, each body proven in games that say they
# have GAX (tools/gba_gax_signatures.py)
GAX_TABLE = Path(__file__).with_name("gax_signatures.tsv")
# runs of the music player's assembly as games link it, told whole: the short routines between those the SDK table names
MUSIC_TABLE = Path(__file__).with_name("music_signatures.tsv")
THIRD_PARTY = ("GAX Sound Engine", "Krawall", "Maxmod")  # those tables' libraries: never called the SDK's
PADDING = (b"", b"\0\0", b"\xc0\x46")  # what a split may leave after the body, up to the next word
OBJECT = "object\t"  # how a whole object's line starts
ABS, THUMB, ARM = "a", "t", "b"  # a linked field: an address, a Thumb `bl`, an ARM `b`/`bl`
MEMORY = (0x02000000, 0x0A000000)  # what a linked address can be: RAM, registers, video memory, the cartridge
COMPILER = "compiler runtime"  # the table's library for what the compiler brought
RUNTIME = "compiler runtime (libgcc)"

Field = tuple[int, str, int, int]  # offset, kind, which reference of the function, addend


def cleared(code: bytes, fields: tuple[Field, ...]) -> bytes:
    """The body with what a linker writes set to zero: an address whole, of a branch only its distance."""
    out = bytearray(code)
    for at, kind, _, _ in fields:
        if kind == ABS:
            out[at:at + 4] = bytes(4)
        elif kind == ARM:
            out[at:at + 3] = bytes(3)
        else:
            for half in (at, at + 2):
                out[half], out[half + 1] = 0, out[half + 1] & 0xF8
    return bytes(out)


def write_branch(code: bytearray, at: int, kind: str, distance: int) -> None:
    """Make the branch at `at` lead `distance` bytes from itself, as a linker does."""
    if kind == ARM:
        code[at:at + 3] = (distance - 8 >> 2 & 0xFFFFFF).to_bytes(3, "little")
        return
    offset = distance - 4 >> 1
    code[at:at + 2] = (0xF000 | offset >> 11 & 0x7FF).to_bytes(2, "little")
    code[at + 2:at + 4] = (0xF800 | offset & 0x7FF).to_bytes(2, "little")


@dataclass(frozen=True)
class Whole:
    """A library object's code as a linker leaves it: its functions keep their distances."""
    digest: str
    size: int
    libraries: str
    fields: tuple[Field, ...]
    members: tuple[tuple[str, int, int, str], ...]  # (name, offset, size, "c" or "asm")


def _fields(packed: str) -> tuple[Field, ...]:
    return tuple((int(at), kind, int(ref), int(addend)) for at, kind, ref, addend in
                 (field.split(":") for field in packed.split(",") if field != "-"))


def parse(lines) -> dict[int, dict[tuple[Field, ...], dict[str, tuple[str, str, str]]]]:
    """{size: {linked fields: {digest: (name, "c" or "asm", libraries)}}} of a table's lines."""
    out: dict = {}
    for line in lines:
        if not line or line.startswith(("#", OBJECT)):
            continue
        digest, size, name, made, packed, libraries = line.split("\t")
        out.setdefault(int(size), {}).setdefault(_fields(packed), {})[digest] = (name, made, libraries)
    return out


def parse_objects(lines) -> tuple[Whole, ...]:
    """The table's whole objects."""
    out = []
    for line in lines:
        if line.startswith(OBJECT):
            digest, size, packed, members, libraries = line[len(OBJECT):].split("\t")
            out.append(Whole(digest, int(size), libraries, _fields(packed),
                             tuple((name, int(at), int(length), made) for name, at, length, made in
                                   (member.split(":") for member in members.split(",")))))
    return tuple(out)


def _lines() -> list[str]:
    """The app's tables, less any whose file a copy of the app lacks."""
    out = []
    for table in (TABLE, MUSIC_TABLE, THIRD_PARTY_TABLE, GAX_TABLE):
        try:
            out += table.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
    return out


@cache
def _table() -> dict:
    return parse(_lines())


@cache
def _objects() -> tuple[Whole, ...]:
    return parse_objects(_lines())


def sizes() -> tuple[int, ...]:
    """The sizes of the functions `identify` may name."""
    known = {size + len(pad) for size in _table() for pad in PADDING}
    return tuple(sorted(known | set(libgcc.SIZES) | {2, 4}))  # (2 and 4: a call thunk, bare or padded)


def _linked(code: bytes, fields: tuple[Field, ...]) -> bool:
    """Whether every cleared field holds what a linker would have written there."""
    places: dict[tuple[bool, int], int] = {}
    for at, kind, reference, addend in fields:
        if kind == ABS:
            value = int.from_bytes(code[at:at + 4], "little")
            if not MEMORY[0] <= value < MEMORY[1]:
                return False
        else:
            value = (thumb_bl_dest if kind == THUMB else arm_b_dest)(code, at, at)
            if value is None:
                return False
        place = value - addend & 0xFFFFFFFF
        # an address and a distance can't be compared without knowing where the function is
        if places.setdefault((kind == ABS, reference), place) != place:
            return False
    return True


def found(table: dict, body: bytes):
    """(name, "c" or "asm", libraries, linked fields) of each of the table's functions this body is."""
    for fields, digests in table.get(len(body), {}).items():
        hit = digests.get(hashlib.sha256(cleared(body, fields)).hexdigest())
        if hit is not None and _linked(body, fields):
            yield *hit, fields


def _same_body(code: bytes, body: bytes) -> bool:
    """One function, whether the split or the library kept its alignment."""
    short, long = sorted((code, body), key=len)
    return bool(short) and long.startswith(short) and long[len(short):] in PADDING


def _unbroken(own: dict[int, str], read):
    """(object, its address, its bytes) of each library object that lies whole around a function known by its own bytes.
    `own`: {address: name} of those."""
    holding: dict[str, list[tuple[Whole, int]]] = {}
    for whole in _objects():
        for name, offset, _, _ in whole.members:
            holding.setdefault(name, []).append((whole, offset))
    tried = set()
    for vram, name in own.items():
        for whole, offset in holding.get(name, ()):
            base = vram - offset
            if (whole, base) in tried:
                continue
            tried.add((whole, base))
            code = read(base, whole.size)
            if (code is not None and len(code) == whole.size and _linked(code, whole.fields)
                    and hashlib.sha256(cleared(code, whole.fields)).hexdigest() == whole.digest):
                yield whole, base, code


@cache
def _assembly() -> tuple[tuple[int, tuple[Field, ...], dict[str, tuple[str, str, str]]], ...]:
    """(size, linked fields, {digest: ...}) of the table's hand-written functions, the longest first."""
    out = []
    for size, shapes in _table().items():
        for fields, digests in shapes.items():
            if hand := {digest: hit for digest, hit in digests.items() if hit[1] == "asm"}:
                out.append((size, fields, hand))
    return tuple(sorted(out, key=lambda entry: -entry[0]))


def extents(rom: bytes, functions, base: int) -> dict[int, int]:
    """{address: size} of the listed functions that are the SDK's hand-written ones, however long the split made them.
    `functions`: (address, size), and `rom` is loaded at `base`. Reading code can't tell where these end: umul3232H32
    goes on in ARM code, one routine runs on into the next, and the interrupt dispatcher shares its constants with the
    code before it. The library's own bytes can."""
    out, own = {}, {}
    known = set(sizes())

    def read(address, size):
        return rom[address - base:address - base + size] if address >= base else None

    # what a body has to open with is not in the table: a hash per size is quick enough for the few sizes there are
    for address, size in functions:
        code = read(address, size)
        if size in known and (hit := identify(code)):
            own[address] = hit["name"]
        for length, fields, digests in _assembly():
            if length < size:
                break
            body = read(address, length)
            if len(body) == length and _linked(body, fields) \
                    and (hit := digests.get(hashlib.sha256(cleared(body, fields)).hexdigest())):
                out[address], own[address] = length, hit[0]
                break
    listed = dict(functions)
    for whole, at, code in _unbroken(own, read):
        for _, offset, size, made in whole.members:
            address = at + offset
            if made == "asm" and address in listed:
                same = _same_body(read(address, listed[address]), code[offset:offset + size])
                out[address] = listed[address] if same else size
    return out


def placed(rows, read) -> dict[int, dict]:
    """{id: identity} of the functions only their place in the game proves. `rows`: (id, address, bytes) of the
    project's functions; `read(address, size)`: the game's bytes, or None.

    A function whose own bytes name it is never listed (`identify` has it), and one that two objects would name
    differently gets no name."""
    known = set(sizes())
    rows = [(fid, vram, bytes(code or b"")) for fid, vram, code in rows]
    own = {vram: hit["name"] for _, vram, code in rows if len(code) in known and (hit := identify(code))}
    found_at: dict[int, dict[str, tuple[str, bool, str, bytes]]] = {}  # address -> name -> (evidence, from C, libraries, body)
    for whole, base, code in _unbroken(own, read):
        for member, at, size, made in whole.members:
            found_at.setdefault(base + at, {}).setdefault(member, (
                f"All {whole.size} bytes of the library object around it are here unbroken, {member} among them, "
                "with a function its own bytes prove", made == "c", whole.libraries, code[at:at + size]))
    # every division calls the same __div0, by that name
    calls = {thumb_bl_dest(code, at, vram + at) & 0xFFFFFFFF for _, vram, code in rows
             if (at := libgcc.zero_call(code)) is not None}
    if len(calls) == 1:
        found_at.setdefault(calls.pop(), {}).setdefault("__div0", (
            "The compiler's division routines call it for a division by zero", False, COMPILER, b""))
    out = {}
    for fid, vram, code in rows:
        names = found_at.get(vram, {})
        if vram in own or len(names) != 1:
            continue
        (name, (evidence, from_c, libraries, body)), = names.items()
        if not (_same_body(code, body) if body else libgcc.returns_at_once(code)):
            continue
        what = "excluded from C matching by the library setting" if from_c else "hand-written, no C coverage"
        out[fid] = {**_identity(name, _corpus(libraries), code,
                                f"{evidence}; {what}.", from_c, libraries), "placed": True}
    return out


def _corpus(libraries: str) -> str:
    if libraries in THIRD_PARTY:
        return f"{libraries} (third-party library)"
    return RUNTIME if libraries == COMPILER else "AGB SDK library"


def _identity(name: str, corpus: str, code: bytes, evidence: str, from_c: bool, variant: str = "") -> dict:
    # linked_exact: the fields a linker writes are part of the proof, so the function's references don't undo it
    return {"name": name, "names": [name], "corpus": corpus, "bytes": len(code), "reference": "", "variant": variant,
            "target_sha256": hashlib.sha256(code).hexdigest(), "linked_exact": True, "evidence": evidence,
            **({"from_c": True} if from_c else {}), **({"third_party": variant} if variant in THIRD_PARTY else {})}


def identify(code: bytes) -> dict | None:
    """The SDK or runtime function these bytes are, or None."""
    from .split import call_via

    if name := call_via(code):
        return _identity(name, RUNTIME, code, "The compiler's call thunk (one `bx` through a register): "
                                             "hand-written, no C makes it.", False)
    for pad in PADDING:
        body = code[:len(code) - len(pad)]
        if code[len(body):] != pad:
            continue
        hits = list(found(_table(), body))
        if len({name for name, *_ in hits}) > 1:
            return None  # one body, two functions: no identity
        for name, made, libraries, fields in hits:
            other = libraries in THIRD_PARTY
            if made == "asm" and not fields:
                return _identity(name, _corpus(libraries) if other else "AGB SDK assembly", code,
                                 f"The complete body is {libraries if other else 'the SDK'}'s own hand-written "
                                 "routine, byte for byte; no C coverage.", False, libraries)
            what = f"{libraries if other else 'SDK'} library {'C' if made == 'c' else 'assembly'}"
            if libraries == COMPILER:
                what = "The compiler's runtime library"
            how = (f"every byte matches except the {len(fields)} field{'s' if len(fields) > 1 else ''} the linker writes, "
                   "which are consistent" if fields else "every byte matches")
            return _identity(name, _corpus(libraries), code,
                             f"{what}: {how}; excluded from C matching by the library setting.", True, libraries)
    if name := libgcc.identity(code):
        how = ("every byte matches" if libgcc.zero_call(code) is None
               else "every byte matches except its call to __div0")
        return _identity(name, RUNTIME, code, f"The compiler's arithmetic routine: {how}; excluded from C matching "
                                             "by the library setting.", True)
    return None


def placed_in(net, proj) -> dict[int, dict]:
    """`placed` for a project's current functions."""
    rows = net.project_store(proj["id"]).all("SELECT id, vram, target FROM functions WHERE project_id=? AND size>0", proj["id"])
    return placed([(r["id"], r["vram"], r["target"]) for r in rows], net.reader(proj))


def record(net, proj) -> None:
    """Note the SDK's name on the library functions that stay in the function list as C: the matched ones, and the open
    ones of a project that keeps library code for matching. Background naming shows it, and gives it to the function
    (app/sdk_names.py; the compiler's own `memcpy` too: each rename is judged). A match is never touched here."""
    from ...app.maintenance import checkpoint
    from ...read_cache import patiently

    if not net.is_rom(proj) or net.fork_slug(proj["slug"]) or proj["slug"] in net.links:
        return
    store = net.project_store(proj["id"])
    known = sizes()
    by_place = placed_in(net, proj)
    rows = store.all("SELECT id, size, target, meta FROM functions WHERE project_id=? AND status IN ('open', 'matched') AND "
                     f"(size IN ({','.join('?' * len(known))}) OR json_extract(meta, '$.sdk_identity') IS NOT NULL OR "
                     "id IN (SELECT value FROM json_each(?)))", proj["id"], *known, json.dumps(sorted(by_place)))
    hits = {r["id"]: hit for r in rows if (hit := identify(bytes(r["target"] or b"")) or by_place.get(r["id"]))}
    prints = patiently(lambda: net.twins.prints(proj), what="the twin fingerprints") if hits else {}
    for row in rows:
        checkpoint()
        hit, target = hits.get(row["id"]), prints.get(row["id"])
        identity = {"names": hit["names"], "corpora": [hit["corpus"]], "fingerprint": target.key, "size": target.size,
                    "evidence": hit["evidence"].split(";")[0], "exact": True,
                    **{key: hit[key] for key in ("placed", "third_party") if hit.get(key)}} \
            if hit and target else None
        if json.loads(row["meta"] or "{}").get("sdk_identity") == identity:
            continue
        with store.tx() as db:
            fresh = db.execute("SELECT target, meta FROM functions WHERE id=?", (row["id"],)).fetchone()
            if fresh is None or fresh["target"] != row["target"]:
                continue
            meta = json.loads(fresh["meta"] or "{}")
            meta.pop("sdk_identity", None)
            if identity:
                meta["sdk_identity"] = identity
            db.execute("UPDATE functions SET meta=? WHERE id=?", (json.dumps(meta) if meta else None, row["id"]))
