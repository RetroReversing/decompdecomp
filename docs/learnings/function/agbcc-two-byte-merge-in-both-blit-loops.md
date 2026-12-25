---
title: agbcc transparent blit runs the whole two-byte merge in each loop
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-25
---

A GBA line blit of two 240-halfword loops: the first draws each source halfword's low byte, the second its high byte,
skipping zero (transparent) bytes. The draft had one test a loop (saved best 1325 after seven attempts). The target's
high loop loads 0 and still tests it (`lsrs r0, r0, #8; movs r3, #0; cmp r0, #0` ... `cmp r3, #0`) and its low loop
masks twice (`ands r3, r6` twice): both loops run the whole two-byte merge of the neighbouring tile blit, the other
channel zero.

Source change, all measured with the app's judge under the project's own profile. The loop counter is a `u16` counting
down from 240, `v` is read from the destination before the source:

- low loop: `lo = *src++; lo &= 0xFF; hi = lo >> 8; lo &= 0xFF;` then both `if`s
- high loop: `c = *src++; c &= 0xFF00; hi = c >> 8; lo = c & 0xFF;` then both `if`s: 0
- parameters used directly, no `src = arg1;` copy (with it: 60, one order row)

Failed experiments (do not repeat):

- one `static inline` merge used by both loops, the source in a `c` of its own: 200 at best; combine folds the low
  loop's two masks into one (`ands` missing) and keeps two in the high loop
- the low loop's shape in both loops: 15, the high loop's source stays in `r3` (one variable for source and `lo`)
- `lo = 0;` written as a literal in the high loop: 720, the dead test is folded away

One function; decomp-repair rule `thumb_two_byte_merge_both_loops` writes it.
