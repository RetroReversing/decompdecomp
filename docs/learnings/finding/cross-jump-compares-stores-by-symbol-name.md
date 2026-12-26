---
title: cross-jumping compares stores by symbol name, so an equal store kept out of a shared tail has another base
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 35-instruction N64 mode setter: `if (v == 2) { A = x; B = y; C = 0; G = v; return; } if (v == 1) { .. } else { .. } G =
v;`, `A`..`G` four consecutive halfwords. The target ends the first arm with its own `j; sh $v1, %lo(G)($at)`, while the
other two arms share one `sh` of the same register to the same address right before the return.

Written with `G = v;` in the arm, the store is cross-jumped into the shared one (850). The saved best kept them apart
with the literal, `G = 2;`, which costs a `li` (105).

**The source change:** the arm's store through the neighbouring global, `*(s16 *)((u8 *)&A + 6) = v;`, 105 -> 0 (isolated
judge, then the app). A record view of the four halfwords and a pointer `s16 *p = &A; p[3] = v;` are exact as well, so
the original probably wrote the arm through a record or a pointer.

**What decides it** (read in the source): `find_cross_jump` in jump.c compares the insns before the two jumps with
`rtx_renumbered_equal_p`, and that compares a `SYMBOL_REF` by its name. `A + 6` and `G` link to one address and are
different RTL. So two equal stores that the target keeps apart are spelled through different symbols.

**Failed (850 to 2545):** `return` in every arm, the store in every arm, a three-way `switch` in either case order, a `u16`
or `s32` parameter (its narrowed copy goes to another register).

**Repair:** decomp-repair rule `arm_store_neighbour_symbol_kept_apart` (#6406).
