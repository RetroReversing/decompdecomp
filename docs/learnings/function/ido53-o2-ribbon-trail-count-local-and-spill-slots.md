---
title: IDO 5.3 -O2, a ribbon-trail drawer - one spill slot off, a loop count held by the loop's test, and temporaries numbered from the function's end
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-25
---

An N64 trail drawer (1222 instructions: a billboard basis, keyframe interpolation, three vertices a segment), saved at
59793 under ido-7.1. It is 5.3 code: the same C scored 32224 under 7.1 and 19766 under 5.3. The tell is `i++` on an
`s16`, which narrows through a fresh temporary under 5.3. Exact judge, then the app's own trial and `suggest` for this
function only.

The steps that moved it, each measured on this function:

- **Every float temporary (`$f4 $f6 $f8 $f10`) off by a constant step through the whole function:** 2676 -> 35 by
  turning round the operands of the last vertex sums (`p0[0] + pos[0]`, not `pos[0] + p0[0]`). The first differing row
  was at the top and the cause at the bottom. Look at the last float statements before tuning the first ones.
- **A record copy's address registers:** `*(last = &obj->prev[i]) = *(Vec3 *) pos;`, not two statements. 35 -> 4 when
  found, 20 -> 0 on the finished source (decomp-repair `record_copy_through_assigned_pointer`).
- **Registers `$fp`, `$f28`, `$f30` left unused, address registers in another order:** the number of basic blocks. A
  callee-saved register's first use is charged per block, so an empty block (`goto L; L:;`) at the end and one before the
  side vector's transform gave the target's choice. Without any block at the end 16151; one to eight of them 0.
- **`switch (mode)` on a local set the line before** puts the subject in `$v0`; `switch (mode = p->f)` also takes a word
  of the frame.
- **Three rows left, one spilled value (`1.0f - s`) at `0x98($sp)` instead of `0x9c`:** the loop's test assigns the
  count, `for (i = 0; i < (ct = obj->count); i++)`, the body reads `ct`, and an empty `if (idx) {}` stands in front of
  the `switch`. The local alone 25, the empty test alone 3, together 0 (decomp-repair
  `loop_test_field_count_local_kept_index`).

What the last step says about spill slots, inferred from which edits moved the slot (not read in uopt's source):

- An expression shared between blocks reserves a frame word even when it gets a register. `obj->count` (loaded in the
  loop's test, read in the body) and `t - (s32) t` held two words in front of the weight; the target had one.
- A local is replaced by its expression, and so counts as shared, unless the expression holds a load, one of its operands is
  set again, or two definitions meet (the loop's entry and its end, which is why `ct` stays a variable).
- With `ct` a variable, `idx = (s16) ((s32) t * ct + i)` held no load any more and was carried forward too, exchanging
  `$v0` and `$v1`. The empty test of `idx` kept it a variable.
- Removing one of the two shared operands at a time found the culprit in one run, after hundreds of blind variants had not.
  `cc -S` alone gives the homes in about 25 ms.

Tried without effect on that slot: about 1600 declaration orders, dead stores and empty tests at every statement (5338, on
the version without `ct`), other spellings of the fraction (1395), operand orders of the index, one empty block at each
statement. An empty block in front of `t = (time + spread * i) * rate` does move the slot, but it loads `time` and `rate`
early (2800).

One function. The original source is not known: the empty blocks and the empty test may stand for macros or checks that
compiled to nothing.
