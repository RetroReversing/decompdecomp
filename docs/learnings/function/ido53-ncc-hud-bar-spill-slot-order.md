---
title: IDO 5.3 NCC HUD bar drawer, a spilled argument sum set at the arm's head takes the first spill slot, and `inv > 0.0f` gives two copies of one float
kind: function
compiler: ido-5.3-ncc -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-25
---

A 292-instruction drawer of a two-part HUD bar (15 parameters, three modes, two rectangles). The saved best was 12373 under
`ido-7.1`. A plain typed version written from the target (named `x0, y0, x1, y1, y2, x2` in the order of the
frame slots) scored, unchanged, in the isolated judge:

| profile | score |
|---|---|
| `ido-7.1` | 7862 |
| `ido-5.3` | 7287 |
| `ido-7.1-ncc` | 1551 |
| `ido-5.3-ncc` | 651 |

Signs of C++ here: `w * 1.0f` kept as a `mul.s`, and `y / 2` shared as `sra $t2, $v0, 1; ..; or $v0, $t2, $zero`
under 5.3 (7.1's front end writes `move $at, $v0` first).

The remaining steps, under `ido-5.3-ncc`:

1. `if (1.0f - ratio > 0.0f)` is compiled as `ratio < 1.0f`. Testing the local, `inv = 1.0f - ratio; .. if (inv > 0.0f)`: 651 -> 4. The
   target's two stores of the same float (`swc1 $f0, 0x3C($sp)`, `swc1 $f0, 0x34($sp)`) are that one local. A second local for
   it (`left = inv = ..`) scores 8.
2. The four rows left were two spill slots exchanged: the sum `y + h`, passed to two calls and kept in `$a3`, against the converted
   width. Setting it at the head of the arm, in a local the function already has, `y1 = y + h;` before the `if`: 4 -> 0.

Failed: a local of its own for the sum (`s32 bottom`), set at the call or at the arm's head: 8, or 95 with a second local beside it (one frame word too
many, whatever the block it is declared in). `h + y`: 9. `1.0f * w`: 9. The two sums of the other arm exchanged: 24. An
inline predicate or a ternary for the flag test in place of the flag local: 4, no change.

From m2c's untouched draft the library reaches 0 in one `prove_chain.py` run (16134 -> 0) with the rules of decomp-repair #5980.

The scores are measured on this one function. That uopt hands out spill slots by where a value is first live is a hypothesis that
fits these variants; the compiler's source was not read.
