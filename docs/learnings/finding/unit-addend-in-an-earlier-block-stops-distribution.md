---
title: `(x + 1.0f) * m` keeps its add before the multiply when the 1.0f is set in an earlier block
kind: finding
compiler: SN64 GCC 2.8.1 -G0 -mips3 -O2 -mfp64
evidence: controlled
date: 2026-12-26
---

What the function looked like and the exact compiler and flags:
A 163-instruction path follower of an N64 game (`sn-n64-281`, `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
-ffast-math`). The target scales a speed with `add.s $f0, $f2, $f0` (the 1.0f just loaded with `lui $at` / `lwc1`) and then
`mul.s $f0, $f0, $f1`.

The source change, and the measured result before and after (isolated byte judge; the final source is also the app's match):
- `speed = (dot + 1.0f) * max;`: 1510. The compiler wrote `dot * max + max`, a multiply first and then the add.
- `one = 1.0f;` as the function's first statement and `(dot + one) * max`: 15.
- `one = 1.0f;` just after the function's first `if (..) { .. }` block: 0.

The rule: under -ffast-math combine distributes the product over the sum when it sees the literal 1.0 beside the multiply. Combine only
joins instructions of one basic block, so a local set in an earlier block hides the value from it. The constant is still loaded at its
use, so the target shows no trace of the local: an add of a freshly loaded 1.0f before a multiply is the sign. Where the local is set decides
the registers left (15 against 0).

Library: `unit_addend_local_after_first_guard` (decomp-repair #6779), 1510 -> 0 in one child.

What is controlled evidence and what is one function:
One function; each spelling was changed alone in the exact source.
