---
title: IDO 5.3 assigns the double register pair from initialization order
kind: finding
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-27
families: independent_statement_swap
---

One N64 formatter derives a quotient and remainder from an unsigned time value. It converts the input to `f64`, divides by a linked nonvolatile `f64` scale, and converts the quotient to `u32`. It then subtracts the scaled quotient and converts the remainder to `u32`. Both candidates kept these conversions and used the same linked scale and formatter.

Using a separate `u32` quotient and reusing the input parameter for the remainder lowered the decompdecomp linked score from 1094 to 690. This recovered the frame and callee-saved remainder register. Capturing the scale once at entry lowered the score to 35. The seven remaining differences were a complete `$f0` and `$f2` swap spanning the linked `lwc1` loads and the `cvt.d.w`, `add.d`, `div.d`, and `sub.d` instructions.

With both locals declared at block entry, assigning the unsigned-to-double conversion **before** filling the scale local swapped those two register pairs. The judge reported linked byte equality at score 0 across 118 instructions. The compiler still scheduled the scale load early. Changing declaration order alone, adding `register` to the input double, and narrowing the locals' scope all stayed at 35.

This result is verified on one function. The isolated assignment swap accounts for all seven register differences. The existing `independent_statement_swap` family emitted the exact submitted C from the 35-point candidate with separate assignments.
