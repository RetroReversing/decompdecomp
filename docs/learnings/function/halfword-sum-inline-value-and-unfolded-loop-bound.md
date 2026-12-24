---
title: a halfword member's sum through an s32 inline, and a constant loop bound kept in a saved register
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mfp64
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags: a 122-instruction N64 menu row setup (SN GCC
2.8.1, `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`): a list append with six two-word iterator slots, a
virtual call, four item initialisers, then a four-pass loop that appends each row and sets its position. The target
holds the bound 4 in a saved register (`slt $v0, $s5, $fp`) and reads the row's y with `lh` although the sum is stored
to a halfword.

The source change, and the measured result before and after (scores, the judge used; the app's judge):

- `for (i = 0; i < n; i++)` as `while (1) { if (i >= n) break; ... }`: 1637 to 1337.
- No base-pointer local for the global item array; index the symbol at every site: 1337 to 577. The local took a saved
  register, so the bound lost its own and reload folded the compare to `slti`.
- The bound assigned after the first call rather than in its declaration: 350 to 80 (with smaller order edits between).
- The y sum passed through `static __inline__ int wide(int v) { return v; }`: 225 to 0 alone on the form without it.
  It gives `lh` and the target's `addu` order; a direct store loads `lhu`. Library rule
  `halfword_sum_store_inline_value` (decomp-repair #5536).

Failed experiments that would otherwise be repeated: the sum in a block local or a statement expression stays at 20 to
25; a setter taking `&item->y` scores 1705 (the address becomes a register of its own); setting the bound twice with a
dead first value changes nothing.

What is controlled evidence and what is one function: one function; the rule's child was judged 0 on its pre-fix source.
