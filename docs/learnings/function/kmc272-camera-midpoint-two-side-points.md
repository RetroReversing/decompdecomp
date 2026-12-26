---
title: A camera routine trying two points beside a midpoint, exact at the first typed compile and from its draft by rules (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 310-instruction N64 camera routine, saved best 19378 (m2c's untouched draft), byte-identical in the app with no change of
compiler or flags. It sits just before one of the three in `kmc272-three-camera-routines-inline-predicate-and-helpers.md` and
was typed from the target with that match's record, prototypes and three-call `static inline u8` predicate. Every instruction
was right at the first compile; the one wrong thing was a double read wrongly from the ROM (0x3FFE6666.. is 1.9, not 0.95),
which the judge reports as a score of 1 with "your data for D_... differs".

What the source is: the middle of two actors, their difference scaled by a double (`d.x *= 1.9;`), rotated by +50 and -50
degrees into two points, the nearer one tried first and the other if it is blocked. Four `f32 x, y, z` locals whose `y`
nothing sets: the target's frame has pairs 8 bytes apart, the locals 16 apart. Each point is written to two record members
as a chain, `C.probe.x = C.lookTo.x = p1.x;`, in x, y, z order.

**From the draft, with the library** (decomp-repair #7291, `prove_chain` with nine families named): 19378 -> 15424
(`frame_float_pair_vector_ends`) -> 8646 (`byte_call_or_ladder_u8_inline_predicate`) -> 5658
(`m2c_leading_float_arguments_of_pointer_call_dropped`) -> 3058 (`m2c_negative_offset_pair_store_chain_pointer_after`) -> 1158
(the ladder again) -> 368 (`unknown_symbol_offsets`) -> 148 (`float_argument_bits`) -> 18 (`goto_draft_restructured`) -> 4
(`frame_addressed_pair_vector_ends`) -> 0 (`independent_statement_swap`).

- `f(temp_fa0, sp30, p, &D, 1)` in a draft, where the same callee takes three arguments elsewhere: the two floats were only
  left in `$f12` and `$f14`. Dropping arguments from the end keeps them and loses the pointers.
- `p = D - 0xC; D[-0xC] = v; D[0] = v;` is `D[0] = D[-0xC] = v; p = D - 0xC;`. A chain's outermost address is formed first, and
  the rest is reached from it. Neither half does anything alone (2600 and 2600, together 0). The draft needs no record for it.
- Before all of these rules existed, three greedy runs with every family offered (up to 2400 judged variants each, from a draft
  with the stale floats or the ladder already fixed) ended at 3509, 1824 and 1610: `frame_float_vectors` pairs the slots
  wrongly (0x28 with 0x30), and `symbol_address_local` names the address in a local. Both score well early and lead away from
  the source. With the rules, only the nine named families were run, not every family.
