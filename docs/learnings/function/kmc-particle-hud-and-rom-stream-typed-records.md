---
title: Nine particle, track, HUD and ROM-stream functions written once from the target, and their last edits (KMC GCC 2.7.2)
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

Nine open functions of a racing game, saved at 2223 to 11913: five of a particle emitter (draw, seed, update a triangle,
draw a sprite, emit from track nodes), a car's asset loader, a track segment's transform, a menu's status bars and a
double-buffered ROM reader. Each was written once from the target with typed records, then edited.

The source change, and the measured result before and after (scores, the judge used):

`fast_judge.py`, confirmed by the app's verdict:
- Emitter draw (2850 -> 2330 -> 0): the last type is an `s32`, not a `u16` (no `andi 0xffff`); the inner skip loop is one
  `while` with the type test as its third condition, not a `for` with `if (p->type == last) break;`.
- Particle seed (2045 -> 40 -> 0): a clamp written as a macro that spells the quotient twice, not an inline helper.
- Triangle update (482 -> 167 -> 0): docs/learnings/finding/kmc-leftover-copy-from-zeroed-nibble-angles.md.
- Particle sprite (12 -> 0): 8 missing frame bytes were not a pad. `v = &verts[count]; count += 4;` on the `s16` global, in
  place of `first = count; count = first + 4; v = &verts[first];`, gives them.
- Asset loader (0 at the first compile): one record for the game's state and one for the car.
- Segment transform (7525 -> 3874 -> 2718 -> 2250 -> 0): the matrix apply is a macro with one function-level vector and
  if/else arms, not an inline; the flags are `s16`, which leaves `move`s of their sign extensions; the counters are set
  before the matrix call; `heading += 180; heading += angle;` in two steps, since `h + 180 + angle` hoists `angle + 180`.
- Node emitter (3565 -> 0): a byte member read into an `s16` before its guard (625 without), `if (x == 1) {...} else if (x > 1)
  continue;` and not a switch (470), the random term converted with `(f32)` (2210), and the group's step as one parenthesised sum (265).
- Status bars (3373 -> 325 -> 0): the player count is a member of the game's record, which holds its address in a saved
  register; the position table is `const`, so reads of it may pass the display list's stores.
- ROM reader (2650 -> 1155 -> 565 -> 460 -> 0): minimums as `c = n; if (a < n) c = a;`, `need = 0; if (...) need = 1;` in place
  of `need = !(...)`, block locals for the clamped sizes, and `i ^= 1` as the last statement of the loop's body, not in
  the `for` header (which swaps the likely branches around the counter's step).

decomp-repair rules `switch_one_zero_default_continue_as_if`, `guarded_byte_member_local_s16_before_guard` and
`zero_angles_from_masked_flag_nibbles` make the edits the library lacked; most other last edits it already finds.

Failed experiments that would otherwise be repeated:

- Emitter draw: the skip loop as `if` and do-while 2090; the frame in a local 825.
- Particle seed: the inline helper taking values 2045, taking pointers 40, never 0.
- Status bars: the display list's cursor as a struct member or an array element, to order the first call's arguments: 7855.
- ROM reader: `for (...; i ^= 1, k++)`, `continue` for the skipped buffer and `need & (1 << i)`: all still 460.
