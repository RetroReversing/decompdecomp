---
title: A sprite-list loop's masks are bit-fields of an extern record array, not of a cast address
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-29
---

A 46-instruction GBA function that hides every sprite from an index on, in the copy of the sprite list kept in work RAM.
m2c draws a pointer from a literal address and masks: `t = i * 8; p = t + 0x03004FF0; *(u16 *)(p + 2) = (0xFFFFFE00 &
*(u16 *)(p + 2)) | 0xF0; ...`, in a loop over a u8 counter tested with `lsls #0x18; bge`.

**The target.** The array's address, both halfword masks, `0x3F` and `0xF0` are set before the loop (one mask through `mov r12, r0`), but y's
`movs r0, #0xA0` stays inside, and each field is `ldrb r2; adds r0, r4, #0; ands r0, r2; strb r0`. The hand-tuned mask
version (1340) kept hoisting `0xA0` too, which three earlier runs took for a limit of the C.

**The change.** An `extern` array of 8-byte sprite entries (`x:9`, `shape:2`, `size:2`, `tile:10`) and
`for (i = arg0; i < 128; i++) { D_03004FF0[i].x = 240; D_03004FF0[i].y = 160; ...shape = 0; ...size = 0; ...tile = 0; }`:
0 on the first compile (standalone judge and the app). `u16` or `u32` units, and y as a byte or as `u16 y:8`, are all exact.

Each half alone, from the raw draft (2195):

- the `for` loop with the masks kept (y stored as a byte): 1790;
- the members of the typed array inside m2c's own `do`/`while`: 960;
- the loop and the bit-fields, reached through a pointer or a cast of the literal address: 1000;
- the same through a cast `extern u8 []`: 1180, also as a pointer to an array of records;
- the typed array with the masks written by hand: 3030.

So when bit-field C leaves only the registers and the order of the hoisted constants wrong, check how the record is
reached: declare the symbol with the record's type and subscript it. Which pass tells the two apart was not traced.
old_agbcc gives the right instructions in other registers. decomp-repair rule `thumb_oam_shadow_entry_array_members` goes
from the raw draft to 0 in one step.
