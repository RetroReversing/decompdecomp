---
title: A loop end just before a case label stops CSE following into the arm
kind: finding
compiler: KMC GCC 2.7.2 -O2 -g
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags: a 232-instruction mode update with a
`switch` over four states, `-G0 -mips3 -mgp32 -mfp32 -O2 -g`. A constant compared at the function's top and stored
in `case 0` sits in `$s0`; the target's `case 1` loads it again (`addiu $v0, $zero, 2; sw $v0`), ours stored the
saved register, which also swapped the `$s0`/`$s1` of two constants (the extra use raised its allocation priority).

The source change, and the measured result before and after (scores, the judge used): an empty
`do { } while (0);` after the `break;` that ends `case 0`, before `case 1:`. 305 -> 0 (app judge). `cse.c`'s
`cse_end_of_basic_block` follows a jump into a label only when the previous non-note is a barrier, and stops the
walk back at `NOTE_INSN_LOOP_END`, so the arm starts with no equivalences. Repair rule: `case_gap_empty_loop`.

Failed experiments that would otherwise be repeated: the empty loop at the head of `case 1` (after the label), around
the whole `case 1` body, or around its inner `if` stayed at 305.

What is controlled evidence and what is one function: one function; the pass rule is read from the source.
