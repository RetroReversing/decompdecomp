---
title: A goto search with a stepped record offset is a while over an inline bounded getter
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 66-instruction N64 lookup: find a named record in a counted table, then call on its members. m2c drafts the search as
a goto loop with an index and an offset stepped by the record size, the member read behind two tests that both end in 0.
The draft carried an unused `volatile u64` local to make up the frame (565).

- The search is `while (i < t->count && compare(name, get(t, i)) != 0) i++;`, with `get` a `static inline` that returns
  the member, or 0 when the member flag is clear or the index is out of range. The stepped offset is the loop
  optimizer's reduced multiply and brings its own frame slot, so the pad goes: 0 (the app's judge).
- The steps only pay off together, from the saved best: pad dropped 577, getter alone 1772, getter and loop with the pad
  kept 14, all three 0. The tail's own lookups (index or -1, record or NULL) made no difference, inlined or written out.
- decomp-repair rule `m2c_goto_search_bounded_member_getter_while` (RetroReversing/decomp-repair#6493) makes the three
  as one child.

A matched neighbour in the same file had the same search and getter: its C gave the shape at once.

Two more near-misses of the same project, same profile, each one step from exact:

- a fade's byte argument spelled as a float-to-unsigned ternary with each arm narrowed,
  `(x >= 2.1474836e9f) ? (s32) ((u8) ((s32) (x - 2.1474836e9f) | 0x80000000)) : (s32) ((s32) x & 0xFF)`, is
  `(u8) (u32) x`: 590 -> 0 (`float_unsigned_ternary_cast`, new site, RetroReversing/decomp-repair#6506);
- `f32 sp10[2]; f32 sp18;` passed as `sp10` and `&sp18` is one `{f32 x, y, z}` local: 600 -> 0. The existing family
  `stack_object_value_extent` finds it from the saved best.
