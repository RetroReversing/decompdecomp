---
title: A menu update's nested != / == ladder was a switch with a default (SN GCC 2.8.1)
kind: function
compiler: SN GCC 2.8.1 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 175-instruction menu update in an N64 game (SN GCC 2.8.1, `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float
-mfp64`): a virtual call, a three-way choice on a global, then a jump-table `switch` whose arms pass one of several
tables to a five-argument call (the fifth argument a small constant on the stack).

The source change, and the measured result before and after (scores, the judge used):

- A typed rewrite matched on the second compile (3110, then 0, the app's judge). The one change between the two:
  each arm on a flag bit written `if (!(flags & 1)) { default table } else { ... }`, the negated test first.
- From m2c's draft (7886) the library alone reaches 530: `inverted_guard_ladder`, `stack_argument_tail` (the dropped
  fifth argument), `call_into_arms` (m2c's shared call label), `branch_polarity` three times and
  `join_call_into_arms` twice.
- The last step: `if (g != 1) { if (g == 2) { b } else { d } } else { a }` as
  `switch (g) { case 1: a; break; case 2: b; break; default: d; break; }`, 530 -> 0 (rule
  `nested_ne_default_switch`). The target tests `beq` 1, `beql` 2 and lays the arms out 1, 2, default.

Failed experiments that would otherwise be repeated:

The same three arms as a flat `if (g == 1) ... else if (g == 2) ... else ...` chain are not exact.

What is controlled evidence and what is one function:

One function. The `switch` and flat-chain spellings were judged with everything else the same.
