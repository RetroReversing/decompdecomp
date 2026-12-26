---
title: Doubled triangle indices masked with 0xFF, not 0xFE: halfword parameters, the double narrowed to a byte at each use
kind: function
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mhard-float -mfp32
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

An N64 particle drawer (551 instructions, flags above) that writes two one-triangle commands (0x05) per quad. The target has
`sll $a1, $a1, 1` then `andi $a1, $a1, 0xff` for each index; the usual macro gives `andi 0xfe`, because combine folds
the double and the mask. Forms that keep `0xff` placed each `sll` next to its `addiu`, too early.

The source change, and the measured result before and after (scores, the judge used):

`fast_judge` scores of the whole function, then recorded exact by the app:

- saved best 429; locals declared in the order of their spill slots: 420
- both triangles in one inline with `u8` parameters, some passed already doubled: 325
- `u16` parameters and `(u8)(a << 1)` at each use: 180
- one more nested inline getter around two member reads (block notes only, no code), which lets loop.c hoist one more
  constant `lui` out of the outer loop: 120
- the vertex command written before `cnt = 8;` in its arm: 60
- the shared index as a `u32` parameter, doubled in a statement expression with a `u8` local at each use: 0

Failed experiments that would otherwise be repeated:

About 860 mixes of parameter type, narrowing form and order of the three `or`s; pre-doubled arguments for every index;
384 nested inlines. `u8` or `s32` parameters never went below 325.

What is controlled evidence and what is one function:

One function, exact. The steps were each measured with the others held.
