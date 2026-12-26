---
title: IDO 7.1 uses a separate high-half register for an integer ROM start argument
kind: finding
compiler: ido-7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-26
---

Three N64 state transitions call a transfer routine with a ROM start address, a RAM destination and
the size in bytes. Each saved candidate scored 10. The target used `lui $v0, %hi(start)` followed by
`addiu $a0, $v0, %lo(start)`. The candidate used `$a0` for both halves. Both computed the length as
`subu $a2, $t7, $a0` in the call's delay slot.

Express the ROM start as an integer at the call, while keeping the end-minus-start byte difference:

```c
extern s32 transfer(s32, void *, s32);
extern char start[], end[], destination[];

transfer((s32)start, destination, end - start);
```

When the candidate declares a prototype, use `s32` for its first parameter along with the cast. With an
existing old-style declaration, the cast alone sufficed. All three went from 10 to 0 at their current
profiles and were verified byte-identical by the app. The rule `ido_integer_rom_start_argument` tries this
rewrite when the target has the split address and the length subtraction for the same call.

Local and register pointer temporaries, separate length assignments and integer casts confined to the
length stayed at 10 on the typed case. Adding `-g3` to the original source scored 460 on the typed case
and 300 on one old-style case. An `-mfp64` probe failed to compile.

This is controlled source evidence on three callers from one game sharing one callee. The IDO pass
responsible for the register assignment was not isolated.
