---
title: a menu builder with a lost leading call argument and a two-byte emptiness test (SN GCC 2.8.1)
kind: function
compiler: SN GCC 2.8.1
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 160-instruction menu builder: `if (state.slot >= 0) { .. } else if (..) { .. } else switch (..)`, each arm filling rows
of a `char [][0x20]` table with sprintf and one shared call taking the row count. SN GCC 2.8.1
`-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`.

The source change, and the measured result before and after (scores, the judge used):

The saved m2c draft scored 1065 on the app's judge; a typed rewrite reached 0 on the second compile. Measured as
steps from the draft:

- One arm's sprintf had lost its FIRST argument (the row buffer, built in `$a0` from the row base the other calls
  share): `f(fmt, c ? x : y)` for `f(buf[3], fmt, c ? x : y)`. Alone it scores worse (1095).
- A flag stored in the `bltz` delay slot is a store before the `if`, not the head of the then-arm.
- A search's `base = D_X;` local at the top of the function, used once or twice as `base + K`, is written at the
  use. Together with the two above: 45.
- m2c's jump from an `if` arm into the tail of a `switch` case (two locals for the arguments, `goto`) is one call
  per arm, the rest wrapped in `else`: 35 to 15.
- `v = 0; if (p[0] == 0) v = p[1] == 0; if (v)` on a call result is a
  `static __inline__` emptiness test, `return p[0] == 0 && p[1] == 0;`: 15 to 0.
- Each arm repeats the last sprintf of its if/else pair: the compiler merges the tails and reuses the row base.
  Writing that call once after the `if`/`else` scored 1041 (the base is reloaded).

Failed experiments that would otherwise be repeated:

`prove_chain.py --families all` (400 judged variants) found no child below 1065 from the saved draft.

What is controlled evidence and what is one function:

One function; the step scores are single measurements on the exact judge.
