---
title: A halfword conversion keeps cse from sharing a product between two call arguments, and leaves no instruction
kind: finding
compiler: KMC GCC 2.7.2 -G0 -mips3 -O2
evidence: verified
date: 2026-12-26
---

A rectangle call in a loop over a byte counter, `f(a, i * 20, y, (i * 20) | 1, ..)` (KMC GCC 2.7.2, `-G0 -mips3 -mgp32
-mfp32 -O2`, 168 instructions, four such loops). The target shifts the shared factor twice, `sll $a3, $v0, 2; addu $a3,
$a3, $v0; sll $a1, $a3, 2; ..; sll $a3, $a3, 2; ori $a3, $a3, 1`; ours computed `$a1` and then `ori $a3, $a1, 1`, four
instructions short, with the registers wrong round it.

cse finds the two products equal and keeps one. With the first converted to `s16` they are different expressions at cse;
combine later drops the conversion, because a byte times 20 is known to fit a halfword, so no `sll 16; sra 16` shows it was
there. A repeated shift by the same amount from one register therefore points at a narrow local or cast, not at a
different spelling of the product.

Measured with the app's judge (saved best 490):

- `(s16) (i * 20)` as the first argument, the other a plain `(i * 20) | 1`: 0.
- `s16 x = i * 20;` with `x | 1`, or `s16 x = i * 20; s16 y = x + 1;` (probably the original): 0. With `y = x + 1` in a
  halfword local the `+` also becomes the target's `ori`.
- The cast on the second argument only, `(u16)` on the first, `s32` or `u16` locals: 490.
- `i * 20 + 1` without the cast: 880; with the cast on the first argument only: 400 (an `addiu`).
- `i * 5 * 4`, `(i * 5) << 2`, `20 * i`: the same code as `i * 20`.
- An `s32` counter: 5525 and worse.

decomp-repair rule: `product_argument_halfword_unshared` (#6487), 490 -> 0 in one child; all 924 children the library had
offered before scored no better than the best. One function, four loops.
