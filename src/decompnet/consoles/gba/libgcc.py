"""agbcc's libgcc routines (division and the 64-bit multiply), told by their bytes.

ARM7 has no divide instruction, so `/` and `%` compile to calls to `__udivsi3`, `__umodsi3`, `__divsi3` and
`__modsi3`. A game links its own copy of them, which the split lists under an automatic name (sub_08020D74), so the
judge refused the compiler's names as unknown functions and no function that divides could match. Which routine a
function of the game is, is proven from its whole body, never guessed from a name or from where a candidate calls it:
a `/` linked to the game's modulo would otherwise give the game's bytes.

The digests are of both libgcc sources agbcc ships (gcc_arm/config/arm), assembled for arm7tdmi:
lib1thumb_981111.asm (returns with `mov pc, lr`; what games link) and lib1thumb.asm (interworking, `bx`). Each body
has one `bl __div0`, whose offset depends on where the game linked it: its four bytes must be a `bl` pair and are
left out of the digest. Every other byte must be the routine's.

`__muldi3` is libgcc2.c's C as old_agbcc -O2 builds it without -mthumb-interwork (`pop {r4-r7, pc}`): it calls
nothing, so its whole body is the digest. Its 64-bit types are lost in a machine draft, which never reaches it.
"""

from __future__ import annotations

import hashlib

# name, length, offset of the `bl __div0` (None: no call), SHA-256 of the body with those four bytes zeroed
_ROUTINES = (
    ("__udivsi3", 120, 112, "738a1c4be8a9780b177a341d9990e3236eec5e775dc0cc3cadf15a2d87a3e4d9"),
    ("__umodsi3", 192, 184, "d729ce38d5db231cc258fa4eb194b1f20c14ea2d5e2909b6b50018174685c4c0"),
    ("__divsi3", 146, 138, "86d88dba52244f6aa5045aa2f7c40da92ee1c8f006bf5291afad492a50214bdf"),
    ("__modsi3", 206, 198, "2237a35551c3ebe3709396e3c005288bafddcdfd4260f15615227da13e6bdd67"),
    ("__udivsi3", 122, 112, "71cc04ae969cd1d4807fd2c694394feb5f815ade64a5d9d0b86d609f9c87838a"),
    ("__umodsi3", 198, 188, "f692258d0abf0cfb03ea9429de9f995a9d365d3c505c28fe153207b9dcddc5b1"),
    ("__divsi3", 148, 138, "67a478960dad8643ded5ce8e53c681aff1a1e99aaac7c93384cf5c4b2eb1ead5"),
    ("__modsi3", 216, 206, "7fef1553e6e57b34415ec56bd8962736172cae432f154e2a91e89286822b5cf3"),
    ("__muldi3", 112, None, "d857546c6b037216853d139ba1d164c2a71b81b8d73a96fb15ff7e29fe79d669"),
)
_PADDING = (b"", b"\x00\x00", b"\xc0\x46")  # what a split may leave after the body, up to the next word
SIZES = tuple(sorted({length + len(pad) for _, length, _, _ in _ROUTINES for pad in _PADDING}))


def identity(code: bytes) -> str | None:
    """The libgcc routine this function's bytes are, or None."""
    found = _routine(code)
    return found[0] if found else None


def zero_call(code: bytes) -> int | None:
    """Where a proven division routine calls __div0, from its start; None for any other function."""
    found = _routine(code)
    return found[1] if found else None  # (__muldi3 calls nothing)


def returns_at_once(code: bytes) -> bool:
    """Whether a body is libgcc's __div0: a bare `mov pc, lr` (or `bx lr`, with interworking) and its alignment."""
    return code[:2] in (b"\xf7\x46", b"\x70\x47") and code[2:] in _PADDING


def _routine(code: bytes) -> tuple[str, int | None] | None:
    for name, length, call, digest in _ROUTINES:
        if len(code) < length or code[length:] not in _PADDING:
            continue
        body = code[:length]
        if call is not None:
            if body[call + 1] & 0xF8 != 0xF0 or body[call + 3] & 0xF8 != 0xF8:
                continue
            body = body[:call] + bytes(4) + body[call + 4:]
        if hashlib.sha256(body).hexdigest() == digest:
            return name, call
    return None
