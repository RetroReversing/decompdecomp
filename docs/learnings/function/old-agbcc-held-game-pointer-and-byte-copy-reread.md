---
title: A game pointer held across a call and a byte copied for its test cost a spill together (old_agbcc)
kind: function
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

A 242-instruction GBA sound channel starter, `old_agbcc -mthumb-interwork -O2`, saved best 1853. The frame was 4 bytes too
large (`sub sp, #0xc` for `sub sp, #8`): a pointer the target keeps in `r7` was spilled. The target loads the game pointer
again after the calls (`ldr r0, =0x03005F78; ldr r0, [r0]; adds r0, #0xcc`), where ours kept it in `r6`, and it loads one byte twice
(`ldrb r3, [r7]; cmp r3, #3; bhi; ldrb r4, [r7]`), where ours moved the first load.

The source change, and the measured result before and after (scores, the judge used):

On the saved best, in the app's judge: the game pointer read from its cell after the calls instead of from a local, alone 3100;
`if (*p <= 3) { r = *p; }` for `b = *p; if (b <= 3) { r = *p; }`, alone 3343; both 20; then the two stores through a staged table
pointer written as elements, `(*(s32 **)(g + 0xC4))[i] = v;`, 0 (alone 1833). decomp-repair #7914's rules
`thumb_held_global_pointer_and_byte_copy_reread` and `thumb_staged_table_pointer_element` make the two steps.

A typed rewrite with `extern Game *D_ADDR;` read at each use was 3215 at the first compile and 0 with one more edit: the byte
that indexes a table in both arms of an `if` read into a `u8` local before the `if` (the target loads it above the `cmp`).

Failed experiments that would otherwise be repeated:

- The same rewrite under `agbcc`: 3820 before that last edit.
- The offset table read written as one expression on the best, `p + *(s32 *)(off + (s32)(p + *(s32 *)p))`: 85 where the
  separate loads give 0.

What is controlled evidence and what is one function:

One function; each subset of the edits was judged. That the arm's second `ldrb` is lost to cse when a local holds the first is a
hypothesis, not checked in the compiler's dumps.
