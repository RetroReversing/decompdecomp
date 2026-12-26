---
title: range pair ordered in block locals, a member's own cursor, and call results as nested arguments (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

Four N64 functions of one game (KMC GCC 2.7.2 `-G0 -mips3 -mgp32 -mfp32 -O2`), each stuck at 2938 to 3330 after 11 to
24 attempts, all exact within three batches of compiles once written as plain typed C.

- A rotated bounding box (153 instructions): two corners converted, turned by a call and stored as a box whose ends are
  put in order. The target tests each pair with `lh $v0; mtc1; cvt.s.w; c.lt.s; bc1f` and `move $a0, $v0` in the slot.
- A sorted draw-list loop (109 instructions) over 12-byte entries, with a switch in a switch.
- Two script commands (150 and 118 instructions) that read their operands with one getter and pass them to a call.

The source change, and the measured result before and after (scores, the judge used):

Box, 3095 -> 0 (app judge). Each pair is a block with its own locals, the old end stored first:
`{ f32 v = x + src->x; s16 old = box->x0; if (old < v) { box->x1 = v; } else { box->x1 = old; box->x0 = v; } }`.
One shared `s32` for the old end loads `$a0` directly and turns the branch into `bc1fl`. The three blocks also make the
frame's hole of 0x18 bytes (8 a block), which the saved best had padded with `f32 sp[8]`. The other edits: a stray
halfword argument dropped, three dead or shared locals gone, members for the field macro. Without any one of them the
finished source scores 100 to 1778 or does not compile; decomp-repair #6792's five rules do them in order.

Draw list, 2938 -> 0. m2c's second cursor `q = (u16 *)((u8 *) &TABLE + 8)` is the entry's member `e->kind`: loop.c makes
the second register itself and sets it after the hoisted constants (490 -> 270 alone). The packet's words stored
through a record, not `((s32 *) g)[0]`, let the scheduler load a global above them (490 -> 220 alone); both give 0
(decomp-repair #6770).

Script commands, 2947 -> 0 and 3330 -> 0. Write the getter's results as nested arguments, `f(obj, -1, get(p, 3), get(p, 5),
get(p, 6))`, with no locals. A pointer used in two arms is one shared local (401 -> 14); a default of -1 belongs in
the `else` (625 -> 0). The library reaches 0 on both by itself with `prove_chain --families all --max-judged 2500`;
the default cap of 400 stopped the first at 461.

Failed experiments that would otherwise be repeated:

- Box: one function-level `v` with an `s16` old end 1560, with an `s32` one 1422; the sum stored back into `x` 540; an
  inline helper with an `s32` old end 1422 (with `s16` it is exact).
- Box: dropping the call's leading float (`leading_float_call_arg_drop`) scores better than dropping the halfword at
  first, but the target loads `$f12`: the chain then stops at 590.
- Script command: the first arm's record address through the shared pointer local, 1674.

What is controlled evidence and what is one function:

Leaving one edit at a time out of the two finished sources (box) or trying all subsets (draw list) is controlled; that
8 frame bytes belong to each block was seen on the box only.
