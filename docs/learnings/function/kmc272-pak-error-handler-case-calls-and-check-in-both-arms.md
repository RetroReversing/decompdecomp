---
title: A controller-pak error handler has one call per case label and its check written in both arms
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 345-instruction N64 function, a jump table over negative error codes. The searched best stood at 9152. Written once
from the target with typed prototypes and one `ret` it was 1740, and two edits closed it (the app's judge: 0).

- 1740 -> 1120: the jump table gives two neighbouring cases different addresses, `j L; addiu $a0, $zero, 1` and
  `addu $a0, $zero, $zero; L: jal`. Each label makes the call with its own constant and the rest is shared by a `goto`;
  one call behind both labels with an `if` on the code gives one address and a compare.
- 1120 -> 0: in a retry loop the target keeps -8 in a saved register though it compares with it once, and rebuilds an
  address ours keeps. The `if (ret == -8)` after an `if`/`else` is written in both arms. loop.c finds one compare's
  constant not worth moving ("not desirable") and moves it when two compares share it; jump2 then merges the copies.

A `slti -1`, `slti -3`, `== -7` ladder on a call's result is a `switch` with cases -7, -3, -2 and 0.

Controlled: decomp-repair `case_pair_selected_argument_own_labels` and `trailing_check_into_if_chain_arms` (#6628) take
the source with `f(code == A, 1)` calls and one check 2350 -> 1120 -> 0.
