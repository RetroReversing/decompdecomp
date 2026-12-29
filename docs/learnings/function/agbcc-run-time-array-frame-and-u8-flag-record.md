---
title: On agbcc a frame that saves `sp` and moves it in the body is a run-time-sized local array, and an unset flag word is a record of u8 one-bit members (15587 -> 0)
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-29
---

What the function looked like: a 583-instruction path follower of a GBA game, `agbcc -mthumb-interwork -O2`. After the
prologue `add sp, #-0x50; add r7, sp, #4` it copies `sp` into a slot, reaches every local as `[r7, #N]`, takes
another `add sp, #-0x50; mov r3, sp; adds r3, #4` in the body, and ends with `ldr r2, [r7, #0x40]; mov sp, r2`. Its
flag word in `r6` is cleared bit by bit (`movs r0, #2; negs r0, r0; ands r6, r0; subs r0, #1; ands r6, r0`) with
nothing set in it before. m2c wrote one array for the frame and invented a second parameter for the flags.

The source, and what each part is worth in the standalone judge (the app confirmed the 0):

- `s32 max = 4; Ent ents[max];`: the saved `sp`, `r7` as the base and the second `sub`. `Ent ents[4]` scores 19742;
  `const s32 max = 4;` is exact too, so agbcc sizes it at run time either way.
- The `[r7, #N]` slots are plain locals declared in slot order, the array after the local one slot below its pointer.
- `typedef struct { u8 a : 1; u8 b : 1; u8 c : 1; u8 d : 1; } State;` as a local, each member cleared, set and tested by
  name: `if (state.b && !state.a)` is the target's `(r6 & 3) == 2`. No unset variable and no invented parameter. With
  `u32` members 2000 (tests become `lsls; bge`), with a `u32` word and masks 865.
- The array's length written `4` in the calls that pass it. Passing `max` loads `r3` before the argument beside it is
  summed: 510.
- One position value for the first half and another for the second: a local each. Shared, 405.

Everything else was written once from the listing with the matched neighbours' records.

What is controlled evidence and what is one function: each number is the exact C with that one part undone. All from one
function.
