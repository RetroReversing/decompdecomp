---
title: A block move with loaded words staged in temporaries is a record assignment (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

An N64 set-up function of 97 instructions, gcc-2.7.2-kmc `-G0 -mips3 -mgp32 -mfp32 -O2`. It copies an 11-word header from a
loaded block to a global (four `lw`, four `sw`, `addiu 0x10`, `bne`, then three words), allocates three arrays from its
fields, copies the cells and frees the block. The saved best (965) spelled the copy as a `goto` loop on word pointers
with all four words in locals; m2c's draft (2160) keeps the last word of each pass in a local, because its register is
`$a1`, and then passes it and both cursors to the next call.

The source change, and the measured result before and after (scores, the judge used):

`G = *(Header *) base;`: 965 -> 20 alone (fast_judge). Then, each needed for 0:

| edit | score |
|---|---|
| the product `w * (h << 1)` with the plain factor first (in a typed rewrite exact otherwise: `(h * 2) * w` 40, `w * (h * 2)` 45, `w * h * 2` 165) | 15 |
| `if (x >= K) { G2 = 4; } else { G2 = 8; }` for the ternary, with the last call's two stale arguments dropped | 0 |

The last row is a pair: with the stale arguments kept the store in each arm scores 200, and without them the ternary
stays at 15 (its value sits in `$a3`, not `$v0`).

What to try next time, or what failed on the way:

decomp-repair rule `staged_word_block_move_struct_copy` (#6581) writes both spellings of the loop as the assignment and drops
the stale arguments: the draft goes 2160 -> 60 -> 15 -> 0, the saved best 965 -> 20 -> 15 -> 0 (the last step is
`select_store_arms` with `callee_arity_trim`, found by `prove_chain --combine 8`).
