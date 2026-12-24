---
title: a flag returned through another arm, a word cast by value and an unset zero (SN GCC 2.8.1)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 59-instruction frame-finished test in an N64 game: an outer `if` on a global word, a `switch` on a byte of the
record with cases 0, 1 and default, then a second test on another byte. Compiled with the flags above. The searched
best stayed at 1075: it cast the global's value to a pointer (`(s8 *) G`, one load too many) where the target builds
the address (`addiu $a0, $v0, %lo(G)`), returned an unset local in case 0, and set its flag through a `goto` into
the other arm from inside `do { } while (0)`.

The source change, and the measured result before and after (scores, the judge used):

From the searched best, the app's judge, each step alone on top of the previous:

1. `(s8 *) G` -> `(s8 *) &G`: 1075 -> 790 (rule `scalar_global_cast_to_its_address`).
2. `do { v = 0; if (C) { goto L; } return v; } while (0);` -> `return (C);`: 790 -> 5
   (rule `goto_shared_true_return_as_condition`).
3. `return v;` of the never-set local -> `return 0;`: 5 -> 0 (rule `never_set_local_return_zero`).

A plain typed rewrite was also exact: `return a || b;` in each arm, `default: return 1;`, and a
`static __inline__` predicate for the second test.

Failed experiments that would otherwise be repeated:

- Without `default: return 1;` (or `default: break;`) the default case ends in `jr ra` where the target jumps to the
  function's end: 260.
- The second test written `f->frame == 9` in place: 405. The inline predicate, or `(f->frame ^ 9) == 0`, keeps the
  target's `xori; bnez`.
- Rewriting only the second arm's `goto` block as a condition, with case 1 left as it was: 1535.

What is controlled evidence and what is one function:

The scores are judged variants of one function. That every step holds on other functions is not measured.
