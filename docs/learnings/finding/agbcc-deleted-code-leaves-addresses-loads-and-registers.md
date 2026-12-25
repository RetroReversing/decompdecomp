---
title: agbcc: code the compiler deleted still shows as late address loads, a dead load and a saved register
kind: finding
compiler: agbcc -mthumb-interwork -O2 (GBA)
evidence: verified
date: 2026-12-25
---

A 5128-byte GBA options menu (sprite setup, five-language `switch`es, a tile copy, a sprite sliding to a corner), written
whole as typed C from the target, compiled 268 aligned rows off. The jump tables, bit-fields and calls were right. What
was left came from statements that leave no instruction of their own. Every byte was compared after linking at the real
address; the app did not list the function yet, so the app's judge has not seen it.

1. **A store loads its address after its value: the same field is stored twice.** Four stores of 160 to
   `sprite[4..10].y` (`movs r2, #0x60; negs r2, r2; ldr r1, =0x03003260; strb r2, [r1]; adds r4, r2, #0; ldr r3, =...`)
   where plain C stepped one register (`adds r0, #0x10`). Reload rebuilds the address because its pseudo got no
   register: it lives from an earlier use. Storing `y` in each sprite's own setup as well (after `x`) fixed it, 203 rows to
   61, and the register rotation of the rest of the function with it. Flow deletes the first store, so its value can't
   be known from the code (160 and 68 gave the same bytes).
2. **A load nobody reads and a value kept in a saved register across calls: counters that are never read.**
   `ldrb r0, [r5, #0x10]` just before the loop, with the `x` read for a division kept in r4. Two tests before the loop,
   `if (s.x > 20) dx--; else dx++; if (s.y > 86) dy--; else dy++;`, with nothing reading `dx` and `dy`, gave both, 53 rows to 0.
   Assignments of constants (`dx = 1;`) are removed too early and leave nothing, and `s32` counters did not work: `s8` and
   `s16` did.
3. **`movs r0, #1` where ours stores the switch value itself (`strb r4`).** In `case 1` cse knows the switch value is 1.
   The target didn't: the case before it ended in an endless loop (`while (1) { ... if (key) { ...; goto done; } }`),
   whose loop-end note stands between the barrier and the `case 1` label, so cse does not follow the jump there. With
   `do { ... } while (!key); ...; goto done;` it does. (See loop-note-ends-cse-block.md for the same limit in SN GCC.)

Also in this game, each the last step to 0 in the app's judge:

- `v = sine[i] >> 3` with the target's `ldrsh; asrs #3` is `(sine[i] * 32) >> 8` (decomp-repair rule
  `arm_signed_halfword_read_scaled_shift`).
- `p->dir = f() & 7;` where the target masks with a 7 it already holds in r4 from an earlier store (`movs r4, #7` ... `bl` ...
  `ands r0, r4`) is `p->dir = f(); p->dir &= 7;`: the mask as its own statement lets cse share the constant, and the two
  stores still become one (240 to 0; decomp-repair rule `arm_call_result_masked_in_member`).
- `T[i] * 7 * n` is `(T[i] * 8 - T[i]) * n` (440 to 0; the `reassociate` family finds it).
- A `u16` coordinate moved once and used twice: write `y + 30` at both uses, not `y += 30` (2030 to 0).

Tried without effect on point 2: reading the fields into locals, `for (;;)` with `break`, a volatile-style bare read, and the dead test at the
top of the loop (it moves other loads before the loop).
