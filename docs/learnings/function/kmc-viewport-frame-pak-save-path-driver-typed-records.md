---
title: Five functions of a racing game (323 to 424 instructions) written once with types, and their last edits (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

Five functions of an N64 racing game whose saved bests were m2c drafts at 5415 to 24260. Each was written once from the
target, with the records and macros of its matched neighbours. No profile was changed.

The source change, and the measured result before and after (scores, the judge used):

`fast_judge.py`, confirmed by `compile_and_diff`; the app recorded 0 for all five:
- Viewport frame drawer (15605; 2576 -> 0): the viewport macros of its matched sibling are read again for each scissor, but the
  rectangle's `x`, `y`, `w`, `h` and the far corner are locals set at the head, above the first store. The frame was
  0x10 larger than the eight words passed: they are a script call's argument block, `s32 args[12]`, and twelve is the
  most arguments any method of the game's script table takes.
- Pak prompt menu (9580; 15 -> 0): a sibling's menu loop with three rows. Two spilled locals had each other's slots
  (`sw $zero, 0x44($sp)`): `done` is declared before `fadeStep`.
- Path driver update (8998; 1855 -> 0): one 0x124-byte record on the stack, known from its callees. Then three orders:
  `if (!(nextRandom(0) & 1)) { left } else { right }` (570 alone), the flags word set before the counter is cleared
  (1075 alone: it decides whether the global's address goes to a register, `lui; addiu; lw 0($v1)`), and a cleared
  member before a pointer's store (210 alone).
- Pak save (5415; 3317 -> 0): the matched load function with every assignment turned round. Then
  `if (id == 1) n = 1; else if (id == 2) n = 2;` for `if (id == 1 || id == 2) n = id;` (2214 alone; GCC folds the `||` to a
  range test), and `s32 size = 0x600;` for the two allocations and the compare, the other calls keeping the literal
  (756 alone).
- Shadow drawer (24260; 735 -> 0): `&model->mtx[frame][part]`, not `matrices + (frame * 0x100 + 0x178) + part * 0x40`: the member
  reference keeps `sll 8; addiu 0x178` together.

"Alone" is the exact source with that one edit undone. decomp-repair #8263 adds the rules
`header_table_sum_as_two_index_element` and `repeated_buffer_size_in_saved_local`. `prove_chain.py --families all`
already makes the edits at 15, 570, 1075 and 2214, and takes 210 to 2.

Failed experiments that would otherwise be repeated:

- Pak save: the size local at only the second allocation or only the compare: 756, as with neither. At the first
  allocation it makes no difference.
- Viewport frame: `w` and `h` read in the block's stores and the corner summed after them: 2562.

What is controlled evidence and what is one function:

The edits marked "alone" are controlled within their function. The twelve-word argument block is read from the script
table and the frame's size; nothing in the function names its length.
