"""What agbcc's ARM calling convention does with structs that clang's wasm32 one does otherwise (consoles/gba/matched).

agbcc returns a struct or union of at most a word in r0 when it is "integer-like" (thumb.c, `thumb_return_in_memory`;
arm.c, `arm_return_in_memory`), and through a hidden pointer in r0 otherwise. clang's wasm32 returns every struct but a
one-member one through a pointer, so which of the two a struct gets is read from its members, as clang lays them out
(`-fdump-record-layouts`), since the IR's types have lost bit-fields and which members are a union's.
"""
from __future__ import annotations

import re

# the compilers whose sources' rule for this is known (agbcc and what it is built from); another one's is not guessed
THUMB_COMPILERS = frozenset(("agbcc", "old_agbcc", "agbcc-2003", "agbcc-fe8j", "gcc-arm-000512"))
ARM_COMPILERS = frozenset(("agbcc_arm", "agbcc_arm_patched"))
_HEAD = re.compile(r"^\s*(\d+) \| (\S.*)$")
_MEMBER = re.compile(r"^\s*(\d+(?::\d+-\d+)?) \| ((?:  )+)(.*?)\s*$")


def rule(toolchain: str, flags) -> str | None:
    """Which rule a function's compiler follows: "thumb", "arm", "memory" (every struct), or None (not known)."""
    if "-fpcc-struct-return" in flags:
        return "memory"
    if toolchain in THUMB_COMPILERS:
        return "thumb"
    return "arm" if toolchain in ARM_COMPILERS else None


def records(dump: str) -> dict[str, list]:
    """clang's `*** Dumping AST Record Layout` blocks: {"struct P" (or a typedef's name): [members]}, each member
    {"type", "bits" (a bit-field), "members" (a struct or union member's own)}. A name two layouts have is None."""
    out: dict = {}
    for block in dump.split("*** Dumping AST Record Layout")[1:]:
        lines = block.split("***", 1)[0].strip("\n").split("\n")
        if not lines or not (head := _HEAD.match(lines[0])):
            continue
        name, members, stack = head[2].strip(), [], []
        for line in lines[1:]:
            if not (m := _MEMBER.match(line)):
                continue
            depth = len(m[2]) // 2
            text = m[3]
            member = {"type": text.rsplit(" ", 1)[0] if " " in text else text, "bits": ":" in m[1], "members": []}
            del stack[depth - 1:]
            (stack[-1]["members"] if stack else members).append(member)
            stack.append(member)
        out[name] = None if name in out and out[name] != members else members
    return out


def _in_memory(union: bool, members: list, kind: str) -> bool:
    """Whether agbcc returns this struct or union (of at most a word) through memory."""
    if not union:
        return any(not m["bits"] for m in members[1:])
    for m in members:
        text = m["type"]
        if text.endswith("]"):  # an array member is an aggregate that is neither: memory
            return True
        if kind == "arm" and re.match(r"(float|double)$", text):
            return True
        if text.startswith(("struct ", "union ")) or m["members"]:
            if _in_memory(text.startswith("union"), m["members"], kind):
                return True
    return False


def returned_in_register(name: str, size: int, known: dict, kind: str | None) -> bool | None:
    """Whether a function returning the IR type `name` (%struct.P, %union.U) of `size` bytes leaves it in r0.
    None: it can't be told."""
    if size > 4:
        return False
    if kind is None:
        return None
    if kind == "memory":
        return False
    m = re.fullmatch(r'%"?(struct|union)\.(.+?)"?', name)
    if not m:
        return None
    members = known.get(f"{m[1]} {m[2]}", known.get(m[2]))
    if members is None:
        return None
    return not _in_memory(m[1] == "union", members, kind)
