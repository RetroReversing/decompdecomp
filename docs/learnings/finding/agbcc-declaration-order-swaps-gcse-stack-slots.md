---
title: agbcc declaration order swaps the stack slots of two gcse temporaries
kind: finding
compiler: agbcc -mthumb-interwork -O2 (GBA)
evidence: verified
date: 2026-12-25
---

An 848-byte spawn function was exact but for four halfwords: two temporaries the compiler made itself, `i * 4` and
`n * 4` (shared between record subscripts and a delay, live across a call), had `[sp, #0x18]` and `[sp, #0x1C]`
the wrong way round. No statement names them, so there is nothing in the body to move.

Reordering the function's `u16` declarations fixed it, with no other edit: the locals that are spilled themselves
(`i`, `count`, `n`) keep their order, since they get their slots in it, and the rest (`px, py, w4, ratio, h4, j`) are
declared above them. All 848 bytes agree with the ROM after linking at the real address. A random search over orders
found an exact one within 23 compiles, and orders that put `i`, `count`, `n` out of order moved their own slots.

Hypothesis, as in agbcc-dead-stores-reorder-gcse-stack-slots.md: gcse hashes the expression with its operand's pseudo
number, the table order numbers the new registers, and reload gives slots in register order. That case could not be
solved by declaration order and this one could, so try both: declaration order first, because it adds no code.

Two smaller results of the same day, each measured in one function and now rules in decomp-repair (#5603):

- `t[i] * 2 >> 8` keeps `ldrsh; asrs #7` where `t[i] >> 7` on a signed halfword does not (1145 -> 0).
- A callee declared to return `void *` instead of the exact pointer type makes agbcc load the address of the stored-to
  global before the call (16225 -> 10725).
