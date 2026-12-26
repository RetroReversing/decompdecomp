---
title: Two masks in a row that an expression would have merged are separate statements whose stores flow.c deleted
kind: finding
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-26
---

What the case looked like: a 44-instruction state set-up of an N64 game. It loads a flag word once, applies `ori`, `and`, `and`, `or`,
`and`, stores it, applies one more `and` and stores it again. The first two `and` constants (`0xFFFEFFFF` and `-0x11`) stay apart, and
between the two `sw` of the flag word a second flag word is loaded and changed. Saved best 45, with `volatile` casts, mask locals and
pointer copies.

The rule: GCC 2.8's flow pass deletes a store when the next store to the same place overwrites it and no memory is read between them. So

    p->flags |= 0x80;
    p->flags &= ~0x10000;
    p->flags &= ~0x10;
    p->flags |= 0x8000002;
    p->flags &= ~0x40000;
    p->flags2 |= 0x1000;
    p->flags &= ~0x1000000;

leaves one load and two stores of `flags`: `p->flags2` is read between the last two updates, which keeps the store above it. Written as
one expression the front end merges the two masks into `0xFFFEFFEF`.

Measured in the isolated judge, all with typed records and float literals inline (600 of each score but the last is the judge's literal charge):

| Source | score |
|---|---|
| one expression, then `flags &= ~0x1000000; flags2 \|= 0x1000;` | 2255 |
| the masks as statements, same tail | 1290 |
| one expression, tail the other way round | 1325 |
| both | 0 |

Also needed: a `u8` member cleared last in the block before it. A byte store may alias the global pointer, so the pointer is loaded again just
after it, which places that statement.

Failed: the masks as steps of a local (`v &= ~0x10000; v &= ~0x10; p->flags = v;`) keep the constants apart too but stay at 1290.

Library: decomp-repair rules `flag_word_masks_as_statements` then `flag_word_update_below_other_word` (#6383).

What is one function: the scores above. That flow deletes the stores is read from GCC's public source and fits every row; it was not traced
in SN's build.
