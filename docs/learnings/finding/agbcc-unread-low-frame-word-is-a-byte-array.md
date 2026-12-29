---
title: agbcc - an unread frame word below a spilled local is a small byte array nobody used
kind: finding
compiler: agbcc -mthumb-interwork -O2 (GBA)
evidence: verified
date: 2026-12-29
---

A 366-instruction GBA settings menu, right except for its frame: the target has `add sp, #-0x008`, keeps its one spilled local at
`[sp, #4]` and never touches `[sp, #0]`; ours had a one-word frame with the local at `[sp, #0]` (score 32).

`u8 unused[4];` among the declarations: 32 -> 0 (app judge). An array gets its frame home when it is declared, before reload
gives the spilled local one, so the array is the lower word.

Failed experiments that would otherwise be repeated:

- `s32 unused[1];`: no change (32).
- Every order and width of the scalar declarations: `u8` and `u16` pairs 32, `s8` and `s16` pairs 2607, an `s64` 2205 and up.
- The two locals as one record: 600 as words, 9800 as bytes. Initialising them to 0: 1682 and up.

One function. The array is a stand-in for whatever small object the source declared; nothing in the code says what it was.
decomp-repair rule `thumb_unread_word_below_spilled_local` (#7938) offers it when the listing never names the lower word.
