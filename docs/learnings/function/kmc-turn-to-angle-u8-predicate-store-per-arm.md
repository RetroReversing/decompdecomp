---
title: A turn-to-angle setter: a u8 inline predicate and one halfword store per arm (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
families: join_store_into_leaves, halfword_sign_bias_halving, u16_local_widen_u32, masked_flag_u8_inline_predicate
---

What the function (or case) looked like and the exact compiler and flags:

A 137-instruction N64 function, KMC GCC 2.7.2 `-G0 -mips3 -mgp32 -mfp32 -O2`: normalise an angle, return if it is
the current one, then either snap to it or start a turn that lasts a number of frames (60 Hz or 50 Hz). Saved best
1427. The target's tells:

- `andi $v0, $v0, 4; bnez L; li $v0, 1; move $v0, $zero; L: andi $v0, $v0, 0xFF; beqz`: a flag test made a byte;
- `sh $v1, 0x32($s0); lhu $v0, 0x32($s0); bnez`: the frame count read back right after its store.

The source change, and the measured result before and after (scores, the judge used):

- The flag test is a `static inline u8` predicate, `if (o->flags & 4) return 1; return 0;`.
- Each arm of the 60 Hz test stores the count itself (`o->n = t * 60 / 100;` and `o->n = t / 2;`). The two `sh`
  are merged into one after cse, so the read after the join is a real `lhu`.
- The normalised angle is an `s16` local.

Written so: 215 with the count from an inline helper stored once, 0 with a store in each arm (fast_judge, then the
app). From the saved best with its fences opened (822) the library gives join_store_into_leaves 612,
u16_local_widen_u32 562, halfword_sign_bias_halving 550, and masked_flag_u8_inline_predicate 0.

Failed experiments that would otherwise be repeated:

- One store of the picked count: 215 when the helper returns `s32`, 410 when it returns `s16`; cse replaces the read
  back with `andi 0xffff`.
- The angle as an `s32` local, cast at each use: 1214 to 1679.
- Moving the snap and turn arms into inline functions of their own changes nothing.

What is controlled evidence and what is one function:

One function. The store placement is a controlled pair: only that edit separates 215 from 0.
