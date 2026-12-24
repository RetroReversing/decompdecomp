---
title: Flag, base and member-address locals that an inlined helper leaves (SN 2.8.1)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 246-instruction state handler in an N64 game (virtual calls, an inlined "make this the active item" helper with
unread 8-byte stack records), `sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`. A typed
rewrite from the target, with the records as `Slot slots[5]` (`{void *p; s32 pad;}`) and one `headLink`, judged 1230
against 1575 for the m2c-based saved best.

The source change, and the measured result before and after (scores, the judge used):

Four spellings, each needed (app judge, score when only that one is left out; all together 0):

- `f = 0; if (A) f = B == 0; if (f) S` for `if (A && B == 0) S` (`move $v1,$zero` before the first branch,
  `sltiu` for the second test): 410. decomp-repair rule `condition_flag_materialize`.
- The same flag around a nested test (`f = 0; if (C) { ..; f = x >= 4; } if (f) done = 1;`): 510. Same rule.
- A local for a symbol passed on with an offset (`char *m = sym; headLink = m + 8;`, a separate `addiu` after the
  `lui; addiu`): 400. The library's `sum_compound_steps` already reaches it.
- A local for a global array's base and a record pointer of the arm's own (`base = D; rec = &base[i];`): 395
  without the base (rule `element_address_array_base_local`), 50 with the base but the function-wide pointer
  reused (`local_web_split` already reaches it).

Failed experiments that would otherwise be repeated:

- `gameState + 8` written directly, `(Sub *) &D[i]` and `(Sub *) (D + i)`: the scores above; no change in register.

What is controlled evidence and what is one function:

One function. Why each local matters (hypothesis): they are the values an inlined helper's parameters and boolean
result would be; no compiler dump was read.
