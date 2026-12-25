---
title: An object model setter with a slot list, whose matrices must be passed as array elements (IDO 5.3)
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

An N64 flight game's `void f(s32 objId, s32 modelId)`, 356 instructions, frame 0x60, `$s0..$s7` and `$fp` saved. It frees
an object's matrix slots, takes the object out of a counted list of ids, finds free slots for a larger model and copies
the model's 4x4 matrices into the pool. m2c's draft has every list loop unrolled by four (`n & 3`, then four copies),
two `goto` searches, and does not compile (a store through a word global with no cast). The project's profile was
ido-7.1; the exact one is ido-5.3 with the same flags.

The source change, and the measured result before and after (scores, the judge used):

Written by hand as plain `for` loops over typed records, isolated judge (7.1 / 5.3):

1. First compile: 1545 / 3860.
2. The list-shifting loop counts with the same `slot` local as the other loops, and the model id is stored before the
   flags byte: 315 / 2390.
3. `models = state->models` read before `oldId = obj->modelId`: 280 / 2360.
4. The matrices passed as elements of arrays, `mtxCopy(pool[slot], model->mtx[i])` with `typedef f32 Mat4[4][4]`,
   not as `&pool[slot]` of a record: 280 / **0**.

Under 5.3 only the array form turns `i * 0x40` into a register stepped by 0x40. That register (`$s5`) is the last one
free, so the model pointer is spilled to its home (`sw $t5, 0x54($sp)` and a reload at each use). The spill is the sign:
a pointer kept in the frame beside a loop that steps an address by the record's size.

From m2c's draft, by library rules only (`prove_chain.py`, after one rule run alone because the draft does not compile):
39693 at the first draft that compiles, then 0 in 19 steps.

- The unrolled loop over the slot list as a `for`: 39693 -> 15427, the largest step. The countdown loop: 8255.
- The free slot search as nested `for`s: 7020; every web of `$s0` as the one local whose home is `sp44`: 5313.
- `extern u8 *G; G[i]` for `extern s32 G; ((u8 *) G)[i]`: 1674 -> 1259. A cast word global gives other code in the search
  loop than a pointer global.
- `list[n] = 0` for `*(u16 *)(list + n * 2) = 0`: 44 -> 14. The same instructions, but the count moves from `$v0` to `$t0`.

Failed experiments that would otherwise be repeated:

- ido-7.1 stays at 280 with the exact source, ido-5.3-ncc at 925 or more, ido-7.1-ncc at 1590.
- An uninitialised local is not a mistake here: on one path `slot` is read before anything sets it, and the target loads
  it from its home (`lw $s0, 0x44($sp)`). Setting it first changes the code.

What is controlled evidence and what is one function:

The scores are one function's, each measured by the isolated judge. The reading of the spill (array form steps the
address, which takes the last saved register) comes from comparing the two compilations of this function, not from a
small test of its own.
