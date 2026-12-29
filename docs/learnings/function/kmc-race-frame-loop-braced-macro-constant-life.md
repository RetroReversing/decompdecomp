---
title: A 1285-instruction N64 frame loop, typed once: braces in a two-statement macro hoist a constant out of the loop
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: controlled
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

A race's main loop: timers round each stage (`osGetCount`, `multu`, a 64-bit division call), a run of one-time hint tests
on flag bits, a loop over the views that writes display-list packets, a loop over the players. Written once from the target
with typed records; the saved m2c draft (39286) was not tuned. No profile change.

The source change, and the measured result before and after (scores, the app's judge):

- First typed version 6540. Timers as `t = (u64) (osGetCount() - t) * 64 / 3000` (the compiler emits the division call
  itself), the adjacent timer words and arrays as one record, but the first scalar and one indexed word as plain externs.
- The last 25 points: a flag constant 0x20000, tested and then or-ed in the arm. The target makes it in place each time
  (`lui v1; and`, `lui a1; and; or`); ours used `$t0` in both, which is a constant that loop.c moved out of the loop and
  reload then rematerialised. The hint macro had braces, `#define HINT(bit, a, b) { flags |= (bit); show(a, b); }`, used as
  the whole body of an `if`. Without the braces: 25 -> 0. The block's notes take instruction numbers, and `move_movables`
  weighs `threshold * savings * life >= insn_count` with a life counted in them: life 12 passed (1104 against 1032), life
  11 does not (1012). decomp-repair rule `bare_arm_block_opened`.
- An inline absolute difference with two returns: `if (a - b >= 0) { return a - b; } return b - a;`. With the `< 0` case
  first the same source is 1290. decomp-repair rule `inline_difference_two_return_ge_first`.
- The fog packet: two locals (min, max) in the arm and the packet written there. Through a `static inline` helper with the
  same two parameters it is 2095, and the fog record's address loses its saved register.
- decomp-repair rule `u64_scale64_divide_helper_split` turns m2c's division called with two hand-split words
  (`H(d / 67108864, d * 0x40, 0, 0xBB8)`) back into the operator: 39146 -> 22071 on the draft.

How to see it: a constant that is in `$t0` in ours and in an argument or `$v` register in the target, inside a loop. The
`.loop` dump prints each movable's life and savings and the loop's `real insns`; compare the product with the insn count
before changing anything else.

Failed experiments that would otherwise be repeated:

- Making the loop longer, so the test fails by insn count, took about 73 more insns: accessor inlines for the players'
  nodes gave 9 to 18 (still 25), and every form that gave more changed other code. A player pointer local is 4785 to 7315.
- The timer as an inline function instead of a macro: by value 4834, by pointer 5355, reading the counter inside 9364.
- An explicit call of the division function with u64 arguments: 9044.

What is controlled evidence and what is one function:

The braces, the helper's polarity and the fog helper were each put back alone in the matched source and measured (25, 1290
and 2095). The first two are recovered to 0 by the rules. The loop.c account of the braces rests on the dumps of both
versions; the reason for the fog helper's effect is not isolated.
