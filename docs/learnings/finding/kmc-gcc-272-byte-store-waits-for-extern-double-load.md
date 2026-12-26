---
title: a byte store to a member waits for an extern double's load, not for a literal's (GCC 2.7.2 sched)
kind: finding
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 73-instruction N64 function that turns an angle, stores it with a flag byte in a record and sets a global byte. Only the order of
`li; sb` rows was left (`li $v0, 0x20; sb` of the member and `li $v0, 1; sb` of the global, both through `$v0`).

**Rule.** `sched.c` `anti_dependence` takes a store to a struct member as independent of a load from a fixed address, except when
the store is QImode. So `sb` to `p->flag` depends on every earlier `ldc1` of an `extern f64`, which raises its priority and that of the later
`li`/`sb` through the same register from 1 to 3 in the second scheduler. A double literal's load is from the constant pool
(unchanging memory) and gives no dependence, so the byte stores keep the order of the C.

Result (the app's judge, KMC GCC 2.7.2 `-O2`):

- the four pool doubles as `extern f64`: 100 at best over 840 orders of the seven statements after the call;
- the doubles as literals (pi, `90.0`, pi, `180.0`), order of the old best: 290;
- the literals and the global's `= 1` moved below the record's stores: 0.

So write pool doubles as literals first, then look at the order of the byte stores: a best tuned with the externs has them in the wrong order, and the
literals alone look worse. Library: `double_literal_global` then `statement_slide` and `diff_guided_store_slide` reach 0 from the 290 child.

Failed: the global as a member of a struct, or the member written through a cast integer address (240 and 100 with the externs).
Also from this function: a call's result kept in `$f8` (`mov.s $f8, $f0`) came from the call written in both arms of the `if`; with one call after it
the literal form scores 170.
Controlled: the dependence is read from the scheduler's dump of the same source. One function matched.
