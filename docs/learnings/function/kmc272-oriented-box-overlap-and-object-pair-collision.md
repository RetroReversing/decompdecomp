---
title: Oriented-box overlap test and the object-pair collision loops around it, written from the target on typed records
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

Two neighbouring N64 functions whose saved bests (2725 and 2750) were m2c drafts tuned by searches. Both reached 0 in a
few compiles from plain C on typed records, not by tuning the drafts.

**The box test (257 instructions).** Four corners go through a matrix, each member is made absolute (`bltzl; negu`), and
the three maxima are compared with the other box, twice.

- Typed records, indexed `for`, early `return 0`s: 2326. One `&&` test per box, with a single `return 0` at the end: 2306.
- The three maxima zeroed after the first call instead of before it: 480. The target shows `addu $s2, $zero, $zero` above
  the `jal` anyway: sched1 moves a pseudo's set up across a call. Written above the call, the zeros are placed before the
  argument set-up. A pointer local for the vector looked right for its early `addiu $s1, $sp, 0x50` and only gave 1786.
- `c + h > -b` instead of `-b < c + h`, in all six lower bounds: 0. A comparison's operands are loaded in written order.
- `corner[i].x = abs(corner[i].x)` for each member, then `if (hx < corner[i].x) hx = corner[i].x;`. MIPS `abs` is one
  instruction to the scheduler, so the loop body is one block; m2c's written `if`s split it (4450).

**The collision loops (356 instructions).** Two outer loops over one object's spheres and boxes, each with two inner
ones over the other's.

- A first parameter the function never reads: the target starts at `$a1` and all three callers pass eight arguments, but
  the draft had seven parameters. `signatures.py` says so. Adding it to the draft alone scored worse (2959).
- Typed record pointers, `if (n != 0) { p = ..; do { .. } while (--n); }`: 1930 at the first compile, then 0 with the
  two pointers of every loop stepped in the other order (`def++; ball++;`). The first step fills the slot of the
  skipping branch (`beql $v0, $zero, L; addiu $s1, $s1, 0x10`).
- `x / 4096` for `bltzl; addiu 0xFFF; sra 12`, and record assignments for the three-word copies.
- The function tests the results of two callees whose matched C was `void`. As `s32` with one result local set in both
  arms they are exact too, and their saved sources were replaced. `return` in each arm instead is not exact (740).

The box test's old saved best held `-(c + h) > b` where the target tests `-b < c + h`: another condition, kept because it
scored lower. Compare a search's conditions with the target before building on them.

Library rules (decomp-repair #6393): `accumulator_zeros_past_first_call` (1826 -> 0 with only that shape undone),
`negated_bound_conjuncts_sum_first` (480 -> 0), `tail_pointer_step_pair_swap` (1930 -> 0),
`loop_member_abs_maxima_direct` (4450 -> 2615, then `pointer_walk_to_index` 0).
