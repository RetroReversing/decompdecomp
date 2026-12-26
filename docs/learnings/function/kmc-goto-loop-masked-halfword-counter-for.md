---
title: m2c's goto loop over a masked word counter is a for over a u16, with the record's last word two halfwords
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-26
---

A 138-instruction loop over eight sound slots. The draft kept a word counter read as `v & 0xFFFF`, left the body through
gotos to a shared step, and read a record's word at +8 where the target has `lhu` (its low half came through a macro cast).

Judge scores (saved best 1315):

- `for (v = 0; v < 8; v++)` over a `u16 v`, `continue` for the gotos: 1010
- the word as two `u16` members, the macro naming the second: 315 alone
- both: 0, with the draft's temporaries left as they were

A plain rewrite with typed records was exact at the first compile too, but only with the failing call written in both arms:
`if (!f(p) && (g(p, &a, &b), a != 0)) { .. } else { h(i); }` gave 558 there (`arm_head_widen` repairs it), 0 as
`if (f(p)) { h(i); } else { g(..); if (a != 0) { .. } else { h(i); } }`. With an `s32` counter that rewrite is 6715.

Library rules: `m2c_goto_masked_halfword_counter_do_for`, `word_member_low_half_macro_split` (decomp-repair #6615).
