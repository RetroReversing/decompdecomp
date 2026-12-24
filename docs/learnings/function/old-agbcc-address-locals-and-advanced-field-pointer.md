---
title: a handle resolve read through address locals, then a far member read by advancing the pointer
kind: function
compiler: old_agbcc -mthumb-interwork -O2
evidence: observation
date: 2026-12-24
---

A 378-instruction GBA state handler starts by resolving a relocation handle (`ldr r1; ldr r0; ldr r4, [r1]; ldr r0, [r0]`,
`ldrh r4, [r4]; adds r4, r4, r0`), then calls a random-number helper and reads a word member past the `ldr` immediate
range with `adds r4, #0xe0; ldr r0, [r4]`: the pointer is advanced in place.

Source change, scored with the app's judge and `fast_judge.py`. An inline resolve helper, or one open-coded
`def = global; if (def) ...` followed by `def->member`, gave `adds r0, r4, #0; adds r0, #0xe0` (the pointer copied) or
the two literal loads in swapped registers. Exact:

    u16 **p = &handleGlobal; u32 *an = &relocBase; u32 b;
    def = (s32 *)*p;
    do { b = *an; } while (0);
    if (def) { def = (s32 *)(u32)*(u16 *)def; if ((u32)def & 0x10000) def = 0; def = (s32 *)((u32)def + b); }
    call();
    def += 0x38;
    if (*def != 0) ...

With `p` and `an` but neither the fence nor the dead bit 16 test only the two literal loads' registers differed (40);
the fence round `b = *an` alone gave 20; adding the dead test gave 0.

Failed experiments: resolve helpers taking the value, or the slot and anchor addresses, with and without the fence and
dead test; `def->member` with a `volatile` pointer or member; adding 0xE0 before the call (advances in place, but before
the `bl`). `prove_chain --families all` from the 40 source found one statement swap (30) and nothing further.

One function: not isolated which of the address locals or the advance does what beyond the scores above.
