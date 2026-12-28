---
title: old_agbcc copies a u8 mask before an `ands` in a later block when the mask is a narrowed shift
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-28
---

What it looked like: a byte mask made by shifting a constant (`movs r0, #0x88; lsls r0, #0x15; lsls r0, r3; lsrs r4, r0, #0x18`),
a test and branch, then `adds r1, #0xBA; adds r0, r4, #0; ldrb r1, [r1]; ands r0, r1`. The candidates had no copy
(`ldrb r0, [r0]; ands r0, r4`), and the pointers beside it were in each other's registers (register rows only, score 50).
m2c reads the mask as `(u32) (0x11000000 << n) >> 0x18`.

The source change: `u8 bits; ... bits = 0x11 << n;`. Combine folds the narrowing into the same four instructions, but the
insn that sets `bits` keeps a REG_EQUAL note. In regmove.c, `reg_is_remote_constant_p` asks only for a register set once, in
another block, by an insn with a REG_EQUAL note, and takes it for a constant; regmove then calls `copy_src_to_dest`, which
puts the copy before the `and` whose memory operand combine folded in (so before the `ldrb`). With r0 taken by
the copy, the byte's address goes to r1, the record pointer prefers r1 too, and the other address moves to r2.

Measured with the app's judge on a 95-instruction GBA sound-channel function: typed C with
`(u32)(0x11000000 << n) >> 0x18` 105 (50 with the masked value in an int local shifted in place), with `0x11 << n` 0.
From m2c's draft: 1500 -> 460 with the mask alone, -> 35 with `TABLE + ((i << 6) + 0xFFFFFF00)` as the element `[i - 4]`,
-> 0 with two m2c locals merged (decomp-repair rules `thumb_byte_mask_constant_shift_u8_local` and
`thumb_biased_shift_index_as_element`, then its `disjoint_local_merge`). agbcc (not old) gives 455 for the matched C.

Failed experiments: about 6,000 spellings compiled of the masked read (types of the mask and result, operand order, compound
steps, pointer locals, casts) over the 0x11000000 form gave no copy. An `s8` mask gives the right registers but a
sign extension (`lsls; asrs`) in place of the copy. A mask that is still live after the `ands` also gives the copy.

One function: the match and the two draft steps. Read in the source, not isolated further: which pass leaves the note.
