---
title: Three KMC near-misses that were another program, a goto scan, a reader that writes, a sign word taken off twice
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

Three N64 functions whose saved best had stalled between 536 and 560; each was exact on the first plain rewrite
(the app's judge). None needed another profile.

**A record table scanned by a `u16` index** (39 instructions, 545). The target loads the table's length once for the
scan, reloads it afterwards, and forms the table address with `lui $v0; addu; lbu` where the draft goes through `$at`.
- `for (i = 0; i < n; i++) { if (rec[i].err == 0) { break; } }` over a 6-byte record array, then the bounded read: 0.
- From m2c's draft: the real loop alone 465 (455 with the masked copies folded). A byte symbol with `i * 6` in the scan
  stays at 455; the same with `(i * 3) << 1`, or the record member at an offset, 0. The guard `if (n != 0)` kept: 100.
- The record member at offset 0 of the byte symbol changes nothing (455): the member must be past the symbol's start.
- decomp-repair rule `goto_masked_index_table_scan_for` (#6494).

**A function adapted from its matched sibling** (90 instructions, 536). The sibling returns `*(s16 *) g(..)`; the target
saves `$a3` in a register of its own and ends `sh $s6, 0x0($v0)`. It is the writer: `void`, one more parameter,
`*(s16 *) g(..) = arg3;`: 0. Register and frame rows had been chased for several attempts. Rule
`sibling_getter_as_setter` (#6503).

**Two divisions by a constant, one narrowed return** (33 instructions, 560). The draft subtracts the dividend's sign
word from a quotient that already has it. `return c ? (s16) (x / 50) : (s16) (x / 60);`: 0. The sign word dropped with
the `if` kept: 795, worse. A `return` in each arm: 1110. Rule `quotient_arms_sign_word_conditional_return` (#6515).

One function each. Before tuning registers, check that the saved best reads every argument register the target saves and
computes the same value.
