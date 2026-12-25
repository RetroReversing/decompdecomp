---
title: IDO -O2 unrolled pixel loops: a float local takes the field, the truncation is masked before its shift, and an uninitialised float is another arm's product
kind: function
compiler: ido-7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 1636-instruction texture recolouring routine in an N64 flight game, IDO 7.1 `-O2 -mips2` (IDO 5.3 scores the same
at every step). A `switch` on the image format with a `switch` on the pixel size inside two of its cases: one loop
converts 16-bit colour pixels through two calls, six loops blend one field of each pixel with a float factor. uopt
unrolls each of the six four times behind a peeled remainder loop. Everybody had released it as too large; the saved
best was a stub (163200) and m2c's draft scored 162766.

In the unrolled bodies the target converts and blends in place, one float register a pixel:

```
mtc1 $t8, $f22; cvt.s.w $f22, $f22; mul.s $f22, $f20, $f22; add.s $f22, $f22, $f2; trunc.w.s $f22, $f22
```

and one arm adds a float it loads from the frame (`lwc1 $f12, 0x84($sp)`) that nothing in that arm stores.

The source change, and the measured result before and after (scores, the judge used):

Isolated `fast_judge` at each step, the app's judge at the end (byte-identical).

1. A plain rewrite of the draft, one statement a pixel,
   `data[i] = ((s32) (f * ((data[i] & 0xF0) >> 4) + K) << 4) | (data[i] & 0xF);`: 52141. The shifted term goes first
   in the `|`; the other way round exchanges the `or`'s operands.
2. A float local takes the field and the blend stays inside the store:
   `c = (data[i] & 0xF0) >> 4; data[i] = ((s32) (f * c + K) << 4) | (data[i] & 0xF);` with `f32 c;` shared by all
   arms. Five arms: 52141 -> 19349. This is what makes the in-place float register; without it ours takes a fresh
   register a step and carries a product across the loop's back edge.
3. The truncated value is masked before its shift, as an SDK field macro would: `(((s32) (f * c + K) & 0xF) << 4)`,
   and `& 0xFF) << 8` in the halfword arm. No `andi` appears (the narrow store makes it dead) but it takes a
   temporary: before it the arm had `$tN` rows only, the target's `mfc1` always into `$t9` where ours rotated.
   Three arms: 19349 -> 725, the instruction count now exact. The arm whose fields are three bits wide (`<< 1`,
   `<< 5`) is exact without a mask and worse with one: try it arm by arm.
4. The arms that scale the whole pixel (float to unsigned conversions) the same way:
   `c = data[i]; data[i] = f * c + K;` for `data[i] = f * data[i] + K;`: 725 -> 61, stack rows only.
5. The float read from the frame is not an uninitialised local of its own. It is the third of three products
   (`kr = (1.0f - fr) * r; kg = ...; kb = ...;`) that the colour arm sets before its loop: the author reused `kb` in
   another arm, where no definition reaches it, so that arm loads the local's home. With `kr, kg, kb` declared
   together where the home is (just above the three output floats of the second call), the spill slots of the
   products and of `count / 2` come in the target's order: 61 -> 0.

An arm with two stores a pixel reads through `p = &data[i];` first; for the single-store arms `data[i]` and `*p`
compile alike once `c` is there.

Failed experiments that would otherwise be repeated:

- Three statements (`c = field; c = f * c + K; store`): 37300 on an arm where step 2's form gave 27912; uopt then
  unrolls some arms twice, not four times, or carries the converted value across the back edge.
- `c = f * field + K; store` (the whole blend in the local): 28097 on that arm. An `s32` local for the field: 40368.
  An `s32` or `u8` local for the pixel read: 29750 to 38763.
- The pointer-and-local form applied to every arm at once before finding step 2: 45859 against 35598.
- `(s32)` or `& 0xFF` on the unsigned arms' result: 1336 to 25788 against 411.
- An extern for the 65535.0f constant in place of the literal: 6361 against 61.
- For the frame: the products written inline spill `count / 2` above them (score 8, four stack words in the wrong
  order) whatever the loop's form (`for`, `while`, guarded `do`) or the products' spelling. Product locals declared
  last beside a separate uninitialised local leave the three slots one word low (8) or the frame 8 bytes large (53).
- `-O3`, and dropping `-Wab,-r4300_mul`: both far worse (62119, 40373 at a point where `-O2` gave 35598).

What is controlled evidence and what is one function:

One function. Each step was measured on it alone, arm by arm (the arms are independent, which is why a grid over one
arm with the others fixed was reliable). That a frame slot read with no store in its arm belongs to a local set on
another path of the `switch` is this function's source; the general point is to look for such a local before
declaring a new one. Two pad arrays remain in the matched source (three words above the products, two below the
outputs) for locals the original declared and never used.
