---
title: agbcc puts a stepped member's old value in the limit's register when both share one local
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: controlled
date: 2026-12-28
---

A 56-instruction bouncing value stepper (a timer test, a halfword stepped by its velocity, clamped at a maximum and a
minimum, then a call with eight arguments) was right but for one register: the target has `ldrh r1, [r5, #0xe]; adds r0, r2, r1`
where `p->pos = v + p->pos;` gives `ldrh r0, [r5, #0xe]; adds r0, r2, r0`.

The source that matched (verified, the app's judge, 10 -> 0):

```c
s32 t;
v = p->vel;
t = p->pos;
p->pos = v + t;
if ((s16)p->pos > (t = p->max)) {
    p->pos = t;
    p->vel = 0 - v;
}
```

Why: a value loaded and used once in one block is local-alloc's, which gives it the sum's register. A local that also
holds the limit lives in two blocks, so global.c allocates it and gives it `r1`, the limit's register.

Measured with the same judge:

- the old value in a local of its own (`u16`, `s16`, `s32`, `u32`), the sum in a local, `p->pos += v`, an `s16` member: all
  10, identical instructions;
- the limit set by a statement before the `if` (`t = p->max; if ((s16)p->pos > t)`): 70, the limit is loaded before the member
  is read again. It has to be set inside the test;
- the shared local declared `u16`: 10. It has to be a word (`s32` or `u32`);
- the same edit on a record's members in place of offset casts: also 10 -> 0.

prove_chain with every family stayed at 10 (705 children). The decomp-repair rule `thumb_stepped_member_clamp_shared_local`
(#7798) makes the edit.
