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
- the compiler's runtime: libgcc.py's divisions and the `_call_via_rN` thunks (split.call_via).
"""

from __future__ import annotations

import hashlib
import json
from functools import cache
from pathlib import Path

from ...arch.arm import arm_b_dest, thumb_bl_dest
from . import libgcc

TABLE = Path(__file__).with_name("sdk_signatures.tsv")
PADDING = (b"", b"\0\0", b"\xc0\x46")  # what a split may leave after the body, up to the next word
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


def parse(lines) -> dict[int, dict[tuple[Field, ...], dict[str, tuple[str, str, str]]]]:
    """{size: {linked fields: {digest: (name, "c" or "asm", libraries)}}} of a table's lines."""
    out: dict = {}
    for line in lines:
        if not line or line.startswith("#"):
            continue
        digest, size, name, made, packed, libraries = line.split("\t")
        fields = tuple((int(at), kind, int(ref), int(addend)) for at, kind, ref, addend in
                       (field.split(":") for field in packed.split(",") if field != "-"))
        out.setdefault(int(size), {}).setdefault(fields, {})[digest] = (name, made, libraries)
    return out


@cache
def _table() -> dict:
    """The app's table, or nothing in a copy of the app without its file."""
    try:
        return parse(TABLE.read_text(encoding="utf-8").splitlines())
    except OSError:
        return {}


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


def _identity(name: str, corpus: str, code: bytes, evidence: str, from_c: bool, variant: str = "") -> dict:
    # linked_exact: the fields a linker writes are part of the proof, so the function's references don't undo it
    return {"name": name, "names": [name], "corpus": corpus, "bytes": len(code), "reference": "", "variant": variant,
            "target_sha256": hashlib.sha256(code).hexdigest(), "linked_exact": True, "evidence": evidence,
            **({"from_c": True} if from_c else {})}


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
            if made == "asm" and not fields:
                return _identity(name, "AGB SDK assembly", code, "The complete body is the SDK's own hand-written "
                                 "routine, byte for byte; no C coverage.", False, libraries)
            what = "SDK library C" if made == "c" else "SDK library assembly"
            if libraries == COMPILER:
                what = "The compiler's runtime library"
            how = (f"every byte matches except the {len(fields)} field{'s' if len(fields) > 1 else ''} the linker writes, "
                   "which are consistent" if fields else "every byte matches")
            return _identity(name, RUNTIME if libraries == COMPILER else "AGB SDK library", code,
                             f"{what}: {how}; excluded from C matching by the library setting.", True, libraries)
    if name := libgcc.identity(code):
        return _identity(name, RUNTIME, code, "The compiler's division routine: every byte matches except its "
                                             "call to __div0; excluded from C matching by the library setting.", True)
    return None


def record(net, proj) -> None:
    """Note the SDK's name on the library functions that stay in the function list as C: the matched ones, and the open
    ones of a project that keeps library code for matching. Background naming shows it, and gives it to a function that
    still has its address for a name (app/sdk_names.py). A match is never touched here."""
    from ...app.maintenance import checkpoint
    from ...read_cache import patiently

    if not net.is_rom(proj) or net.fork_slug(proj["slug"]) or proj["slug"] in net.links:
        return
    store = net.project_store(proj["id"])
    known = sizes()
    rows = store.all("SELECT id, size, target, meta FROM functions WHERE project_id=? AND status IN ('open', 'matched') AND "
                     f"(size IN ({','.join('?' * len(known))}) OR json_extract(meta, '$.sdk_identity') IS NOT NULL)",
                     proj["id"], *known)
    # (the runtime isn't named so: the compiler treats `memcpy` in C as its own)
    hits = {r["id"]: hit for r in rows if (hit := identify(bytes(r["target"] or b""))) and hit["corpus"] != RUNTIME}
    prints = patiently(lambda: net.twins.prints(proj), what="the twin fingerprints") if hits else {}
    for row in rows:
        checkpoint()
        hit, target = hits.get(row["id"]), prints.get(row["id"])
        identity = {"names": hit["names"], "corpora": [hit["corpus"]], "fingerprint": target.key, "size": target.size,
                    "evidence": hit["evidence"].split(";")[0]} if hit and target else None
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
