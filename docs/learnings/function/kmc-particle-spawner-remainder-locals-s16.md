---
title: a word local that takes rand() % K gets the quotient built in its own saved register; a halfword one does not
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

An 847-instruction N64 particle spawner: it fills the next record of a ring, picks a life time, two scales and two small
random bytes in seven arms of `rand() % K`, and for one flag copies the record to the next four slots. The saved best was
19200, m2c's draft 22119. In the draft every arm ended in quotient arithmetic (`t = f(); v = t; q = t / 45; a = q * 3;
w = q * 0x30;`), one arm jumped into another (`goto block_16`), and the use after the join was `(s8) (v - (w - a))`.

The source change, and the measured result before and after (scores, the judge used):

Written once from the target with typed records (`fast_judge.py`, the app's judge; the app recorded 0):

| step | score |
|---|---|
| typed rewrite, `r = rand() % 45` in every arm, record copies, `s16 flags = arg5` | 2605 |
| `p->dist = p->height = 0.0f;` as one chain (two statements give `sw $zero` twice, the target has `mtc1; swc1; swc1`) | 1610 |
| the two `s32` locals that take the remainders and are stored to bytes declared `s16` (`s8`, `u8`, `u16` are the same) | 270 |
| the second loop has a counter of its own | 0 |

The rule behind the third step is in expmed.c, `expand_divmod`: `if (target && GET_MODE (target) == compute_mode) tquotient =
target; else tquotient = gen_reg_rtx (compute_mode);`. With `s32 r; r = f() % 45;` the quotient is built in `r` itself:

    ours (s32)                    target (s16)
    subu  $s4, $v1, $a0           subu  $v1, $v1, $a0
    sll   $a0, $s4, 1             sll   $a0, $v1, 1
    addu  $a0, $a0, $s4           addu  $a0, $a0, $v1
    subu  $s4, $v0, $v1           subu  $s5, $v0, $v1

So a quotient in a saved register (`subu $s4` twice in one remainder) says the local is a word, a quotient in `$v1`/`$a0`
says it is narrower (or that the remainder is part of a larger expression). As a word it also gains references in every arm,
which moves the other saved registers, and the arms' tails stop merging where the target has them merged.

What m2c's draft looks like for a remainder whose last instructions the arms share: jump2 merges the final `subu`s, so the
quotient's two multiples and the dividend cross the join as three locals. Read `v - (w - a)` after a join as `r`, and
`w - a` as K times the quotient (`q * 0x30 - q * 3` is 45, `a * 0x24 - a` is 35).

From the draft the library reaches 0 by a plain greedy chain, with decomp-repair #7470's and #7494's rules:

| family | score |
|---|---|
| `m2c_shared_remainder_tail_in_arms` | 22119 -> 9525 |
| `remainder_byte_stored_locals_s16` | 7295 |
| `halfword_triple_word_and_half_copy_record` | 5095 |
| `m2c_goto_block_move_record_assign` | 4025 |
| `goto_exit_tail_copy` | 3300 |
| `flag_parameter_copy_record_pointer_reused` | 2695 |
| `block_tail_into_if_arms` | 2045 |
| `member_store_declaration_order` | 1435 |
| `constant_store_chain` | 445 |
| `stepped_record_loops` | 225 |
| `narrow_widening` | 20 |
| `constant_chain_swap` | 0 |

Failed experiments that would otherwise be repeated:

- `prove_chain.py --families all` on the finished source with the two locals `s32`: 1405 at best of 1693 children (1420 before).
- `s16 flags = arg5;` (the target has `move $s6, $s1; sh $s6`) is worse alone at every state of the draft (7295 -> 7765, 445 -> 750), and so is
  one pointer for both records (490): together 290. A chain without the pair stopped at 160.
- Keeping the block copy's two cursors as locals (`cursor = record; *(R *) cursor = ..`) scored the same at once and blocked the
  pointer's reuse later.

What is controlled evidence and what is one function:

Controlled: one edit apart on the finished source, `s32` 1420, the zero stores apart 1010, the shared counter 270, and 0
together. The width rule is read in the compiler's source; that GCC 2.7.2 builds elsewhere share it is a hypothesis.
