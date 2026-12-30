---
title: agbcc calls a work-RAM routine through _call_via_rN, N being its argument count
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: observation
date: 2026-12-30
---

A GBA wrapper of a routine the game copies to work RAM, agbcc -mthumb-interwork -O2: `push {r4, lr}; ldr r4, =0x03004D0C;
bl _call_via_r4; pop {r4}; pop {r0}; bx r0`. The register is r4 because all four argument registers are taken; with
0 to 3 arguments it is r0 to r3.

The draft was `sub_X();` in a `(void)` function (the four arguments dropped). Written as
`((s32 (*)()) 0x03004D0C)(arg0, arg1, arg2, arg3);` with four parameters it went from 525 to 0 on the app's judge.
The rule `thumb_work_ram_thunk_call_cast` (decomp-repair) makes it.

Failed: respelling the thunk by its register before m2c makes it write `(? (*)())0x03004D0C()`, which drops every
argument and does not compile, so the draft's exemption for literal-pool pointers (consoles/gba/split.py) stays.
`__attribute__((long_call))` is ignored by agbcc (a GCC 2.96 spelling).

Calls through a register that holds no literal-pool word already draft as `arg0(...)`; a source that names the thunk
(`sub_080442FC(x)`) is a regression from that draft.

Controlled: agbcc output of the 0 to 4 argument wrappers matches the listings. One real function.
