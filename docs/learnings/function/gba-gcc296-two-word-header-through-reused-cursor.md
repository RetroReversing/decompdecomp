---
title: A two-word header stored before a record loop, the second word through the first pointer
kind: function
compiler: camelot-gcc GCC 2.96 -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a list builder: clear a flag, copy 0x80 bytes, store a count and a zero, then fill records in a loop that returns -1 on failure.
`-O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks`.

The source change, and the measured result before and after (scores, the judge used): 2520 (saved best) -> 0, recorded by the app for this function and its copy. Under GCC 3.0 the natural C is exact
(`q = (s32 *)p; *q++ = n; *q++ = 0; p = (u8 *)q;`, the failing return inside the loop). Under 2.96 the same C is 1280, then:

- the cursor `q` and the count reused in a `goto fail` arm after the last return, and the zero stored as `((s32 *)p)[1] = 0`: 1120.
  cse.c's `find_best_addr` rewrites `[p + 4]` as `[q]` at equal cost; `q` living past the block makes it the register cse keeps.
- the global's address in a local (`g = (s32 **)ADDR`): 460.
- the first store in `do { ... } while (0)`, a barrier for sched2 that keeps the later pool loads behind it: 0.

Failed experiments that would otherwise be repeated: each step alone left the others' rows. Locals used in one place only are handled by local-alloc, which took `r3`, `r2`, `r1` in another order.

What is controlled evidence and what is one function: one function and its copy, each step measured on top of the one before. No rule: it is on the repair list as a request.
