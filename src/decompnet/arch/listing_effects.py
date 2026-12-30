"""The calls and stores of an ARM, Thumb or PowerPC listing, counted for app/wrong_program.py (MIPS: mips_effects.py).

Only what the function does to the outside, and nothing a compiler reshuffles: the callees, and how many stores of each
width go anywhere but the frame.
"""
from __future__ import annotations

import re
from collections import Counter

import capstone

from . import arm, ppc, ppc64

_ARM_STORE = re.compile(r'^(?:v?str(?:ex)?(b|h|d)?|stm)(?:..)?(?:\.w)?$')
_PPC_STORE = re.compile(r'^st(b|h|w|d|fs|fd|mw|fiw)')


def _read(modes, call, store, frame):
    def read(code: bytes, refs: dict, name_of, big: bool, vram: int) -> Counter:
        """`refs`: byte offset -> (relocation type, symbol or address, addend)."""
        engine = capstone.Cs(*modes[big])
        engine.skipdata = True  # (literal pools sit among the instructions)
        out: Counter = Counter()
        for address, size, mnemonic, operands in engine.disasm_lite(code, vram):
            offset = address - vram
            if call.match(mnemonic):
                ref = next((refs[o] for o in range(offset, offset + size) if o in refs), None)
                if ref is not None:
                    out['call', name_of(ref[1])] += 1
                else:
                    to = operands.lstrip('#')
                    out['call', int(to, 16) if to.startswith('0x') else None] += 1
            elif (found := store.match(mnemonic)) and not frame.search(operands):
                out['store', next((g for g in found.groups() if g), 'w')] += 1
        return out

    return read


_BL = re.compile(r'^(?:bl|blx)(?:eq|ne|cs|hs|cc|lo|mi|pl|vs|vc|hi|ls|ge|lt|gt|le)?(?:\.w)?$')
_PPC_CALL = re.compile(r'^(?:bl|bctrl|blrl)$')
_ARM_FRAME = re.compile(r'\[sp\b|^sp\b')
_PPC_FRAME = re.compile(r'\((?:r1|sp)\)|^[^,]*, (?:r1|sp),')

arm_effects = _read(arm.CAPSTONE, _BL, _ARM_STORE, _ARM_FRAME)
thumb_effects = _read(arm.THUMB_CAPSTONE, _BL, _ARM_STORE, _ARM_FRAME)
ppc_effects = _read(ppc.CAPSTONE, _PPC_CALL, _PPC_STORE, _PPC_FRAME)
ppc64_effects = _read(ppc64.CAPSTONE, _PPC_CALL, _PPC_STORE, _PPC_FRAME)
