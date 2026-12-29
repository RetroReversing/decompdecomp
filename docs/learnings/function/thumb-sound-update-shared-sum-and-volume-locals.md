---
title: GBA sound driver update: one s16 local for two halfword sums, one u16 local for a level and its master volume
kind: function
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-29
---

Two more functions of the sound driver whose records its matched neighbours declare. Both raw-offset drafts had stalled
under agbcc (5130 for 480 instructions, 210 for 132). Written once from the listing with the neighbours' typed records,
plain `for` loops and `G->list[i].member` at each use, both are exact under old_agbcc. The typed start scores worse than the
draft (7849 and 2780), so go on from it anyway.

**480 instructions, four loops over voices.** The steps from the typed start, all under old_agbcc:

- Two loops add six halfwords and pass the sum on as two bytes. The target has `lsls r0, #16; lsrs r2, r0, #16; lsrs r1, r2, #8`
  in one and a single `lsrs r0, r2, #24` in the other. A `u16 sum` in each block gives the single shift in both. One `s16 sum`
  for the function, read as `(u16) sum >> 8`, gives the target's code in both: 1680 -> 0 with everything else right.
- `muls r0, r1; lsls r0, #8; lsrs r1, r0, #16` for `(u16) ((vel * vol) >> 8)`, where ours has a lone `lsrs r1, r0, #8`: the
  compiler knew that the product fits in 24 bits. It stops knowing when the level's local also receives the master volume:
  `u16 vol; vol = level >> 8; if (vol != 0) vol++; amp = (u16) ((vel * vol) >> 8); vol = (flags & K) ? G->a : G->b;`.
  With `s32 vol` the score is 2495, with `if`/`else` for the ternary 2330.

**132 instructions, a sweep that turns round at the ends of a sample.**

- `ldrh r0, [r3, #4]; adds r6, r0, #0; cmp r6, #0`, twice: there is no local for the count. The field is read at each use
  (`if (s->count == 0) { ..; if (s->count == 0) { continue; } }`). With a `count` local: 425, whatever its type.
- The first range test's branches go straight into the arm that the flag guards, and only the second one sets the flag
  (`movs r1, #1; mov r8, r1`). That is jump threading, not a `goto`: both arms say `over = 1;`. With the goto: 210.

Undoing one edit of the finished source at a time gave the scores for the sums, the count and the goto, and a rule now takes each
back to 0: decomp-repair #7939 (`thumb_block_halfword_sums_one_signed_local`, `thumb_twice_loaded_field_local_read_at_uses`,
`thumb_goto_into_flag_arm_as_flag_set`). `branch_choice_ternary` already makes the ternary. That the wider set of values is what
stops the 24-bit folding is read from the output, not from a dump. All scores are from the app's judge run standalone; both
matches are recorded in the app.
