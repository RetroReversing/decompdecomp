---
title: a constant hoisted into a saved register beside literal stores is a folded offset handed to an inline, in C++
kind: finding
compiler: SN GCC 2.8.1 -G0 -mips3 -O2 -mcpu=VR4300 -mfp64 (C++)
evidence: verified
date: 2026-12-25
---

A 582-instruction N64 save-screen loop (sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float; -mfp32 and
-mfp64 score the same). Inside a loop it draws five sprites, each `S.x = K; S.y = K; draw(&S);`. In the target one y,
`0xA4`, sits in a saved register across the loop (`addiu $s5, $zero, 0xa4` before it, `sh $s5, 0x12($s0)` three times),
every x is formed beside its store in `$t` registers, and the last sprite's address is not hoisted.

The source has the coordinates as locals set before the loop and an inline that takes them as `s16`, compiled as C++:

```c
inline void drawAt(SpriteRec *slot, s16 x, s16 y) { slot->x = x; slot->y = y; queueRecordDraw(slot); }
    x = 0x104; y = 0xA0;            /* before the loop, not in it */
    drawAt(&A, x, y); drawAt(&B, x + 0x4C, y);
    if (frame > 10) { drawAt(&C, x + 0x24, y + 4); if (frame > 20) { drawAt(&C, x + 0x30, y + 4); .. } }
```

Scores (the app's judge): member stores 3135; the inline with literals, in C++, 875; `y` a local before the loop 210;
the same source as C 7670; `y` set inside the loop 3925. The entry order of the initialisers took 210 to 0:
`saved = GLOBAL; again = 1; retry = 0; tries = 5;`, with `again` still declared first (its frame slot comes first).

Why, from the `.loop` dump and loop.c: `move_movables` moves an insn when `threshold * savings * lifetime >= insn_count`.

- A user variable used in more than one block is not movable, so `y = 0xA4` as a local stays put. A literal store's
  constant lives one insn and fails the test. A folded `y + 4` handed to an inline is a compiler register, and the
  inline's block notes count in its lifetime.
- cc1plus leaves more notes than cc1, so lifetimes are longer in the C++ build (see the `unit_as_cplusplus` rule).
- A matched function in the same game drew the same sprites with `drawAt(slot, screen->x + 0x4C, screen->y + 3)`. The
  literal coordinates here differ by the same offsets, which is what gave the shape away: search the matched sources
  for the same globals before searching spellings.

Failed, so not worth repeating: inline parameters of every integer type, const references and C++ methods with literal
coordinates (875 at best), a grid of five site spellings (760 at best), a record pointer local (2975 in C), and the whole
sprite block as one inline (5170).

Two other steps on the way: one function-level `union { char text[64]; Rec rec; }` in place of buffers in separate
blocks (8542 to 3840: this compiler did not share their frame slots), and each call result in a local of its own (3380
to 3135).

Verified: the function is byte-identical in the app. The loop.c reading is checked on this one function only. The steps
are decomp-repair rules (`inline_record_draw_coordinates` and nine more, RetroReversing/decomp-repair#5663).
