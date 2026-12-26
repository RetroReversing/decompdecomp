---
title: Table reads as `lui $at, %hi(D); addu $at, $at, $sN`: subscript an extern declared as an array, a cast is not the same
kind: finding
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A controller set-up loop of an N64 game, 136 instructions, whose best had stalled at 755. It walks four tables, and the target reaches each
through its symbol and a stepped offset (`lui $at, %hi(D); addu $at, $at, $s2; sw $zero, %lo(D)($at)`), with the literals 5 and 0xB kept in
`$fp` and `$s7`.

Only a subscript of a variable *declared* as an array gives that: `extern s32 D[][6]; .. D[i][0]` or an array of records. GCC expands such an
ARRAY_REF as symbol plus register, and strength reduction steps the offset. Written on m2c's scalar externs the address goes to a register, is
hoisted out of the loop and takes the registers the literals had.

Measured with the app's judge on the same loop, every statement right:

- a separate stepped byte offset for each table on scalar externs (m2c's form): 2355
- the counter times the stride in the same byte sums: 3475 to 4295
- a subscript of a cast, `((u8 (*)[4]) &D)[i]`: 4150
- subscripts of externs declared as arrays: 0, as a `for` or a do-while

The other half was the condition: tests that each jump to a shared label with a flag set are one
`if (A && !B && C == 5) { .. } else { done = 1; }`. The SDK's own types (`OSPfs`, 0x68 bytes; `OSContStatus`) gave the strides, and the function
was exact at the first typed compile.

Verified on this function; the four forms are controlled against each other. No JSON rule can retype an extern found inside a substitution yet:
request 1798255548-bd7b on the repair list (widen `global_offset_records`).
