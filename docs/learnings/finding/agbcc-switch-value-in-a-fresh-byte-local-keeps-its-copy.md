---
title: "agbcc: a switch that tests r0 and then r3 is on a byte local set just above it"
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: controlled
date: 2026-12-29
---

A `switch` with cases 0 to 3 whose value is copied and tested through both registers:
`lsrs r0, r0, #0x18; adds r3, r0, #0; ...; cmp r0, #1; beq; cmp r0, #1; bgt FAR; cmp r0, #0; beq; ... FAR: cmp r3, #2`.

The value is a `u8` local that is first set right there: `u8 stage = code - level * 4; ... switch (stage)`. Reusing a
variable that was already set earlier (here the search loop's own index, `j = j - level * 4; switch (j)`) computes the
value straight into it, without the copy, and every test uses one register.

Why: the value is computed in a temporary and copied to the local. `make_regs_eqv` (`cse.c`) makes the copy the preferred
name when its first mention is before the block or its last one is after it. A variable set earlier always is, and the
two become one register; a fresh one is not, the temporary stays in use and the copy survives.

Measured on a 9352-byte GBA function, the other lines equal: switch on the reused index 6 differing places, on a fresh
`s32` 5, on a fresh `u16` 3 (`lsls #0x10`), on a fresh `u8` none (standalone judge 0 for the whole function).

In the same statement the record's address is loaded before the division (`ldr r2, =gOptions; lsrs r1, r3, #2`), which
took a pointer local set first, `options = &gOptions;`.
