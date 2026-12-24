---
title: Two values in one target register are one local, and the conflict moves the constants to r6-r8 (Thumb)
kind: finding
compiler: old_agbcc -mthumb-interwork -O2 (GBA)
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

An actor state initialiser that resolves two relocated handles, sets an animation and compares positions,
`old_agbcc -mthumb-interwork -O2`. Every instruction was right and only registers differed (205). In the target, `r2`
held the raw handle early on and, further down, an animation pointer reloaded through the resolved handle. The byte
zero, the word zero and the constant 8 sat in `r7`, `r6` and `r8`, and the handle's slot address in `ip`.

The source change, and the measured result before and after (scores, the judge used):

205 -> 0 in the app's judge. The steps, measured in the isolated judge:
- One `u32 raw` for both values, `raw = (u32)*slot;` and later `raw = (u32)((Actor *)h)->anim;`, in place of two
  locals. The constants now conflict with `r2` and move up to the target's registers. The score itself hardly moved
  (3495 -> 3485, the clean start had lost the old draft's fences); `fence_solver.py` then took it to 50.
- A never-true test in the first resolve, `if ((s32)h < 0) h = 0;` straight after `h = *(u16 *)h;`: 50 -> 45.
- A never-true test of `h` just before the last `|= 8`, `if ((u16)h & 0x10000) h = 0;`: 45 -> 0. It lengthens the
  live range of the constant 8, whose priority falls below the slot address, so the address is allocated first
  and takes `ip`, and the constant goes to `r8`.

Why it works (compiler pass, the input it keys on), and what failed on the way:

global.c gives a pseudo registers in order of `floor_log2(refs) * refs / live length` and skips registers held by
anything it conflicts with. One variable set twice is one pseudo, whose conflicts are those of both values. Fences
only raise the reference count, so they change the order but never add a conflict: when the solver cannot place a
register, look for a target register that holds two unrelated values and give them one local first. To lower a
priority instead, lengthen the live range with a never-true test inside it.
