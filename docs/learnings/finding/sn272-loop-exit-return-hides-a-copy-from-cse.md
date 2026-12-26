---
title: A loop that returns at the end of an if arm keeps a copy of the count alive in the else arm
kind: finding
compiler: SN GCC 2.7.2 (sn-n64-272-0006) -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

**Symptom.** A void function `if (n is even) { .. do {..} while } else { .. do {..} while } tail` whose else arm, in the
target, reads the count through a copy made before the test (`andi $v0, $s1, 1; bnez $v0; move $v1, $a1`), then computes
`n / 2` a second time from the count's saved register just before its loop (`sll 16; sra 16; srl 31; addu; sra 1; sw`) and
keeps it in a frame word of its own. Ours has neither: cse knows the copy equals the count, so both halves are one value,
the count dies early and the frame is a word pair smaller.

**Cause** (read in `cse.c`, `cse_end_of_basic_block`). With -fcse-follow-jumps a branch is followed into its target only
when a BARRIER stands right before the label; a `NOTE_INSN_LOOP_END` in between stops the walk. After a plain `if` arm the
jump over the else arm is that barrier. When the arm ends in a loop that leaves the function itself, the loop's end note
comes after the last barrier, the else arm starts with nothing known, and the copy and the second half survive.

**Source.** The first arm's loop is `for (;;) { ..; if (--j < 0) { TAIL return; } }`, with the function's tail written out
there (cross-jumping merges the two copies again, so it adds no instruction). The else arm reads `m` (`m = n;` before the
test) everywhere but in `k - n / 2`.

**Measured** (fast_judge under the profile above; the app then recorded 0) on a 261-instruction score popup that lays its
digits out from the middle:

- saved best 2829; the loop exit alone 2924; the loop exit and the copy together 1570.
- offsets `v - (E * 8u + 4)` and `v + (E * 2 - 1) * 4`: 1305. `(E * 2 + 1) * 4` gives `ori r, r, 4` for the target's
  `addiu r, r, 4`, and `v - (E * 8 + 4)` is folded to `(v - 4) - E * 8`.
- the matched C with one step undone: loop exit 1250, copy 789, `s16 n = 0;` in the declaration 445, the digit in a local
  before its store 435, `8u` 200, the second offset 65, `n % 2 == 0` for `!(n & 1)` 5.

**Did not work.** The copy without the loop exit, whatever the test (`&`, `%`, a `switch`, `goto`) and the tail (copied
with `return` after the loop, `goto end`): 2829 and up, since the barrier is still next to the label. An `s32` copy keeps
the second half but not the registers (2250). A second `if (m & 1)` in place of `else` keeps both but leaves the test in
the code (2776). `break` from the endless loop changes nothing; `goto end` from it does part (1995 where the return
gave 1305).

One function is the evidence for the match; undoing single steps of it is the controlled part. decomp-repair #6263 has the
rules: `if_arm_loop_exit_returns_with_count_copy`, `if_arm_loop_exit_returns_function_tail`,
`odd_half_step_offset_kept_apart`, `parity_test_as_remainder`, and `counted_index_zeroed_in_declaration` extended.
