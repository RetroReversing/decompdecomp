---
title: IDO -O2 thick line drawer, an XOR exchange on the parameters, a direction divided in place before atan2, and corners rounded back into the parameters
kind: function
compiler: ido-7.1 -O2 -mips2 -32 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul (ido-5.3 with the same flags is exact too)
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 171-instruction N64 function that draws a thick line between two integer points: it exchanges the points when the
second is higher, takes the direction's angle, and appends four coloured vertices around a half-width offset. The saved
best stood at 5043; notes from five sessions blamed the frame size and the copies of the arguments in `$s0`, `$s1`, `$s2`
and `$s7`, and advised rebuilding those copies as locals. There are no such locals.

The source change, and the measured result before and after (scores, the judge used):

`fast_judge.py`, ido-5.3 and ido-7.1 alike where both were judged. Written by hand from the target:

| form | score |
|---|---|
| parameters exchanged with `x1 ^= x2; x2 ^= x1; x1 ^= x2;`, `f(fy / len, fx / len)`, a local of its own for the squared length | 4346 |
| the squared length in the angle's local | 4336 |
| the two sums for the right-hand corners in the other order | 3255 |
| `fx /= len; fy /= len; f(fy, fx)` | 183 |
| two unused locals out, then the two sums back in the first order | 173, 4 |
| locals in the order of the frame's homes, no unused one | 0 |

Why, as far as it was measured:

- The division in place changes nothing at the call itself (`div.s $f14; jal; div.s $f12` in both), but each component is
  then written twice. In the target both are spilled over the square root (`swc1 $f2, 0x60($sp); jal; swc1 $f16,
  0x5C($sp)`) and the squared length has `$f20` (`mov.s $f12, $f20`). With the division in the arguments IDO keeps one
  component in `$f20` and every float register after it differs. Sharing a local, `angle -= K` and an `if` around the
  body did nothing there (3255 each).
- The order of two statements can look right for the wrong reason: the exchanged sums paid 1081 before the division was
  fixed and cost 169 after it. Test such an edit again after each later one.
- The two rodata constants beside each other, `0x3FC90FDA` and `0x3FC90FDB`, are `1.5707963f` and `1.5707964f`.

From m2c's draft, by library steps alone (`prove_chain.py`, ido-7.1): 9881 -> 5630 (corners rounded into the coordinates
themselves) -> 1237 (the division) -> 24 (the exchange on the parameters) -> 14 (float literals) -> 8 (the `+ 0.5f` sums
unnamed, dead spill copies out) -> 0 (`ido_sp_frame_gaps`).

decomp-repair #5831 has the four new steps as rules: `m2c_rounded_coordinate_on_its_own_local`,
`m2c_quotient_pair_arguments_divided_in_place`, `m2c_xor_exchange_copies_on_parameters` and
`m2c_rounding_bias_sums_at_each_use`.

When it applies (and when it does not):

Two float locals reloaded from the frame right after a call and divided by its result into `$f14` and `$f12` around the next
`jal`. Three matched functions of the same game divide inside the call, without that pair of reloads: there the plain
`f(y / d, x / d)` is right. For the exchange: `xor` rows on saved registers that were just loaded from the argument registers.
