---
title: fields spelled as pointer casts pin a store to a global scalar; the same fields as struct members free it (SN 2.8.1)
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32
evidence: observation
date: 2026-12-27
---

What the function (or case) looked like and the exact compiler and flags:
Large float functions of an N64 racing game's second overlay, written without the game's types: every field was
`*(f32 *)((u8 *)(p) + off)`. The target keeps `sw` of a global counter (a random-number index) below later field loads
and vector arithmetic; ours stored it earlier, and the registers around it were swapped.

The source change, and the measured result before and after (scores, the judge used):
Only the field macros changed, from casts to a member of an anonymous struct, offline with the app's judge:

    #define F(p, o) (((struct { u8 _[o]; f32 v; } *)(p))->v)    /* was (*(f32 *)((u8 *)(p) + (o))) */

- 1090 -> 0 and 435 -> 0 (two functions with the counter), 120 -> 0 (a store that would not move below an argument
  move), 1190 -> 0 (a spawn function).
GCC treats a varying-address struct member and a fixed-address scalar as not aliasing, so the scheduler may cross them;
a plain cast has no such mark and is ordered against the scalar.

Failed experiments that would otherwise be repeated:
- About 30 spellings of the counter's helper (index in a local, `u32`/`s32`/`u16`, store after read, an array pointer,
  `++` then mask) with cast fields: none better than 435 and 1090. With struct members the plainest helper matched.

What is controlled evidence and what is one function:
Four functions with the macros as the only change. The alias rule is GCC 2.7/2.8's known
in-struct/scalar one; it was not traced in this build.
