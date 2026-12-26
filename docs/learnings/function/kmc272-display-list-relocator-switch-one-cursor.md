---
title: A display-list relocator: one record cursor and a three-case switch
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 77-instruction loop over 8-byte commands, by their first byte: 1 adds a base to the second word, 0xFD relocates a texture
address, 0xDF ends the loop. Saved best 1660 after some thirty tries at ladders and named constants.

- `beq 0xDF; slti 0xE0; beq 1; beq 0xFD` is GCC's tree for `switch (p->cmd)` with cases 1, 0xDF and 0xFD: 1660 -> 430.
- The target sets `$s0 = $s1 + 4` after the constants moved out of the loop (0xFD, the masks): strength reduction made
  that register from `p->w1`. A second cursor in the C is set before them (430); one record cursor is exact (0).
- Written from the target with typed records, it was exact at the first compile.

decomp-repair rules `m2c_case_tree_negated_arms_shared_step_switch` then `m2c_second_member_cursor_into_record_cursor`
take m2c's draft 2830 -> 1030 -> 0.
