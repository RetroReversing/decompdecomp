---
title: Two endless loops drafted as gotos, a viewer screen where three loop instructions decide whether 360.0f is hoisted
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function looked like: a 347-instruction N64 viewer screen, an outer endless loop that sets a page up and an inner
one that draws it and reads the pad, three tests that each end the function, an object on the stack. The saved best was
m2c's untouched draft at 13793. Written once from the target with a matched sibling's records, prototypes and inline
setters it was 1187 at the first compile, then 165 and 0 (isolated judge, then the app: matched, 0).

The two edits after the first compile:

- 1187 -> 165: a float constant used twice (`360.0f`) had left the inner loop, taken `$f24` and grown the frame by 8.
  `cc1 -dL` shows why: loop.c moves it when `threshold * savings * life >= insn_count`, its life is 4, and the inner loop
  had 230 instructions. The source has a few more, all of which later passes remove: the "may the buttons be read" predicate
  with a `return` an arm, and the pad reader returning `u16` (its extension folds into `andi 0xD000`; its matched C returns
  `u16` too). Each moved constant lowers the threshold by 3, so with 360.0f left in place the display-list word `0x5003C0`
  is hoisted out of both loops, as in the target.
- 165 -> 0: `flag = arg0 == 2;` in a narrow local (`u8`, `s8` and `s16` all exact). A word flag is computed straight into `$fp`
  and loses the `move`.

What the finished source needs, each score with only that edit left out:

| edit | left out |
|---|---|
| the object's id and angle as members of one stack record, not scalars above `M2C_UNK sp28` | 1821 |
| the released-button test as a `static inline u8` | 1862 |
| the pad reader `u16`, not `s32` | 1032 |
| the page change's three statements inside the inner loop, before its `break` | 1032 |
| the comparison kept as a byte flag | 845 |
| two float triples set by `static inline` functions that take `s32` | 600 |

- The setters: plain record members load every halfword first (2624); setters over separate `f32` externs give 600, as
  without them.
- The returning arms stand in the inner loop in the order they are tested; loop.c moves them behind the loops, the first
  one last. With the inner loop as a `goto` they are not moved at all (5566).

From the untouched draft decomp-repair's families reach 0 in order with #7135's rules: `m2c_passed_frame_object_scalars_members`
12153, `m2c_goto_screen_loop_returning_arms_nested_while` 5681, `m2c_guarded_clear_u8_inline_predicate` and
`m2c_call_masked_by_halfword_bits_callee_u16` 5131, `compared_local_copy_u8_flag` 4136, `m2c_float_triples_from_ints_inline_setters`
3536, then argument, prototype and halving families that were there already, 0.

Failed: `typed_draft` and `record_view_merge` on the draft delete the stores into the stack object as unread locals (on the
repair list), so the frame rule has to run before them.

One function; the scores are from the isolated judge.
