---
title: register copy kept by zero offset
kind: finding
compiler: SN GCC 2.8.1 -O2 -mips3
evidence: verified
date: 2026-12-26
---

A loader (416 instructions, `-G0 -mips3 -O2 -mcpu=VR4300 -mhard-float -mfp64`) allocates one block in two arms of an `if` and
fills its header. The target copies the result twice: `addu $v1, $v0, $zero` in each arm, then behind the join
`addu $s0, $v1, $zero`, once. Afterwards it adds offsets to `$v1` (`addiu $v0, $v1, 0x54`) and stores them through `$s0`.

A plain copy cannot leave that. In one block, cse makes one name stand for both registers, and what cse misses
`optimize_reg_copy_1` (local-alloc.c) finishes: every later use of the copied register becomes the copy, up to its death.
So a register copy with both names used after it means the insn was not a copy when those passes ran.

It was a sum with zero, where the zero is a local set once in an earlier basic block: `off0 = 0; off1 = ..; ..` (the first of
a list of section offsets), then `mem = alloc(..)` in the arms and `obj = (Obj *)(mem + off0);`. cse does not see the constant
across the join; update_equiv_regs marks it REG_EQUIV, and reload writes the sum as `addu $s0, $v1, $zero`.

Measured with the fast judge, then the app's own verdict (exact):

- `obj = mem = alloc(..)` in both arms: 95. The copy goes the other way, `$v0` to `$s0` to `$v1`.
- `obj = mem;` at the join: 445. Straight into `obj`: 410.
- `off0 = 0;` at the head of the function: 35 (two saved registers swapped). Just before the offsets are added up: 0.

Failed: a conditional expression, an inline allocator, a third local in the arms, the sums held in locals above the copy (540),
`do { } while (0)` around the copy (635) or the stores (3733), and the flags -fno-rerun-cse-after-loop,
-fno-expensive-optimizations, -fno-cse-follow-jumps, -fno-cse-skip-blocks.

One function shows it; the passes named are from the compiler's source. decomp-repair's rule
`allocation_copy_through_zero_offset` makes the change.
