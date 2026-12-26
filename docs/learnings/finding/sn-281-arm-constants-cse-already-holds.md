---
title: A constant the tests above already compared is stored from their saved register unless it passes through a byte, and a one-armed pick before a call hides a reload after it
kind: finding
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: controlled
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: an N64 camera turner of 362 instructions,
`sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`. A chain of ifs tests `p->dir == 1` and
`p->dir == 2`, and twelve arms end in `f(x, -1, 50); p->dir = 2;` (or 1, or 3). The target loads the stored constant
again in every arm (`j L; addiu $v0, $zero, 0x3`). It also loads a global's high half again after a call that follows a
float pick (`jal f; lui $s1, %hi(G)`), though `$s1` holds it before the call.

The source change, and the measured result before and after (scores, the judge used): isolated judge, then the app's match.

| Source | score |
|---|---|
| `p->dir = 2;` after each call | 13804 |
| the same through `static inline void turn(s32 side, s8 dir)`, or one `s8 held; held = 2; p->dir = held;` | 4795 |
| then `x = A; if (c) { x = B; } f(x);` as `if (c) { f(B); } else { f(A); }`, twice | 0 |

The tests leave 1 and 2 in registers as words, and cse gives those to the stores, so they live in saved registers over
the calls. A constant in a byte register is not the word cse knows. The second edit gives the call two copies, which
jump.c merges again; the join is then a label with two arms, where cse starts afresh, while it follows a one-armed `if`
straight through.

A related shape, from a logo screen of 182 instructions with the same flags: a default set twice in the target, once in
the slot of the first branch and once at the end of the guarded block
(`addiu $a2, $zero, 0xff; ..; sh $v0, %lo(G)($a0); addiu $a2, $zero, 0xff`), is one assignment below the `if`, not
above it (870 to 0).

Failed experiments that would otherwise be repeated: the helper's parameter as `s32` or `u16` (13804, no change); the byte local
in one arm only (worse than none); `f(c ? B : A)`, and an if/else that still sets the local before one call (4795).

What is controlled evidence and what is one function: the edits were measured one at a time on the otherwise exact
source; the reading of cse and jump.c is from GCC's public source and not traced in SN's build. decomp-repair rules
`halfword_state_after_call_through_byte_local`, `float_constant_pick_call_in_arms` and
`default_constant_below_guarded_store` (#6719) make the three edits; the first two take the camera turner from 13804 to 0.
