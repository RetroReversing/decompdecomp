---
title: old agbcc inline arms keep ternary branches
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: observation
date: 2026-12-31
---

What the function (or case) looked like and the exact compiler and flags: a GBA (ARM7, Thumb) function built with
old_agbcc -mthumb-interwork -O2 keeps plain branches for a `flag ? 0x40 : 0` result and does not mask the u16 values.
The direct ternary is folded into branchless or different code.

The source change, and the measured result before and after (scores, the judge used): put each arm through a small
inline that returns u16, and keep the result in a u16. The function then matched exactly (app judge, score 0).

    static inline u16 bgMosaicBit(u16 on) { return on << 6; }
    u16 bit;
    bit = (cmd->layers & 1) ? bgMosaicBit(1) : bgMosaicBit(0);

A likely reason, from reading jump.c and not proven: a branch survives when an arm is more than one instruction when
that pass runs.

Failed experiments that would otherwise be repeated: one u16 inline around the whole condition keeps the branches but
adds `lsl #16; lsr #16`; an s32 local instead of u16 left 14 rows different.

What is controlled evidence and what is one function: one function, no controlled test.
