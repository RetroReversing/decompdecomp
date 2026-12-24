---
title: A record address copied for one nested arm, and a defaulted argument read once (SN GCC 2.8.1)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mfp64
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 246-instruction status-text builder: several arms of `sprintf` calls on fields of one global record, a flag set in
each arm and a final call when it is set. sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64.
The saved m2c draft scored 1097.

The source change, and the measured result before and after (scores, the judge used):

1. Last text buffer to its real size and the flag set at the end of two arms: 1097 -> 560.
2. The target copies the record's address to a second saved register (`move $s2,$s0`) for one nested arm only.
   `do { } while (0); p = &rec;` at the head of that arm, reads through `p`: 560 -> 185. Without the empty fence CSE
   replaces `p` with the record's address.
3. `v = ""; if (rec.n >= 2) v = plural; f(.., rec.n, v)` written as `n = rec.n; if (n >= 2) v = plural; else v = "";`:
   185 -> 170. The default's address then belongs to two blocks and takes the target's saved register, and the word
   is read straight into the argument register.
4. The flag set once after the two sub-arms' if/else, and m2c's `else do { if .. } while (0);` wrapper written as
   `else if`: 170 -> 0 (each alone stays at 170).

Failed experiments that would otherwise be repeated:

- A shared user variable for the empty string set before the first `sprintf` (560-800): makes it a global pseudo but
  moves its load ahead of the buffer argument.
- The if/else without the value local (about 2000): the word is read again after the join.
- A ternary written inside the call's argument list, on struct members (6255).
- `p = &rec` without the fence, at any place (400 to 560); an inline helper for the arm (1430).

What is controlled evidence and what is one function:

One function. The empty fence is scaffolding the match relies on (a compiled-out debug macro would give the same).
The default-arm rewrite is the decomp-repair rule `guarded_default_reread_value_local`.
