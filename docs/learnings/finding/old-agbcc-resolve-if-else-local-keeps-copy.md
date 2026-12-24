---
title: old_agbcc keeps a resolved handle's copy when both arms set one local
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: observation
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 149-instruction GBA function, old_agbcc -mthumb-interwork -O2. Its first handle resolve copies the loaded handle
before reading the bank (`ldr r1; cmp r1,#0; beq; ldr r0,=bank; adds r3,r1,#0; ldr r0,[r0]; cmp r3,#0; beq; ldrh r3;
adds r3,r3,r0`), with the `else` arm setting the same register to zero. The second resolve in the function has no copy.

The source change, and the measured result before and after (scores, the judge used):

The app's judge. A static inline resolve (with the never-true `(u16)x & 0x10000` tests) scored 230: the copy was
propagated away and the result was copied after the add instead. Writing the first resolve open in the caller, one
local `e` set in both arms and converted after the join, gave the copy and scored 10:

    u16 *e;
    if (o->handle) {
        u32 *bank = &gRelocBase; u32 base;
        e = (u16 *)o->handle;
        do { base = *bank; } while (0);
        if ((u16)(u32)e & 0x10000) e = 0;
        if (e) { e = (u16 *)(u32)*e; if ((u16)(u32)e & 0x10000) e = 0; e = (u16 *)((u32)e + base); }
    } else
        e = 0;
    body = (Body *)e;

The typed rewrite around it took the saved best from 4015 to 2025, value-taking inline helpers to 230.

Failed experiments that would otherwise be repeated:

The 10 left is one row: the inner `beq` should land on the then-arm's lone `b`, ours lands past it. About 400 helper,
if/else and inner-branch spellings, -O3, -g, -fno-thread-jumps and agbcc did not give it. No matched function of this
project has that shape.

What is controlled evidence and what is one function:

One function. Not matched.
