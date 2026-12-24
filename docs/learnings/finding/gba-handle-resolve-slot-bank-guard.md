---
title: GBA relocated handle resolve: slot and bank pointers, never-true mask test
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-24
---

A 30-instruction Thumb leaf resolves a handle (`ldr r1, =slot; ldr r0, =base; ldr r1, [r1]; ldr r0, [r0]; cmp r1, #0;
beq; ldrh r1, [r1]; adds r1, r1, r0; adds r0, r1, #0`), tests a word at `+0xE0` and, if zero, clears bit 2 of a byte
(`movs r0, #5; rsbs r0, r0, #0`) and stores a callback.

Exact with the app's judge:

```c
u16 **slot = &D_slot; u32 *bank = &gRelocBase; u32 base; u16 *p;
p = *slot;
do { base = *bank; } while (0);
if (p) {
    p = (u16 *)(u32)*p;
    if ((u16)(u32)p & 0x10000) p = 0;   /* never true: scaffolding */
    p = (u16 *)((u32)p + base);
}
```

inside a `static inline` getter, with the byte cleared as `s32 m = -5; m &= *flags; *flags = m;`.

Scores on that function: the plain getter 1225; the `s32` mask and load fence 370; the slot read before the base 35;
slot and bank pointers 10; with the guard 0.

A second, 70-instruction function of the same shape keeps two null tests on the handle (the caller's and the
getter's). The same never-true guard before the getter's `if` kept the second test (1010 to 430, then 10 after other
edits). One branch is still threaded past the outer `b` there.

Not general: on two other functions whose saved best differed only in registers (scores 230 and 700) about 1500
forms of this getter gave no gain. The guard is a source shape that compiles to nothing, not something a developer
would write.
