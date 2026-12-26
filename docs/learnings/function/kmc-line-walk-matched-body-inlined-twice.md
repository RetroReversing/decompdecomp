---
title: A matched function's body inlined twice in a line walk (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 207-instruction grid line walk with two loops (x major, y major). m2c's draft held the same nine-probe test (`lbu`, `and`, `bnel`) in
each loop, with `_2` locals: the body of a matched function in the same file, found through the globals they share. Saved best 1553, now 0.

- The test is a `static inline s32 f(s32 cell, s32 mask)` copy of that matched C, called in both loops. Opened in place by hand, with
  everything else exact, it scores 1328: each inlined call has pseudos of its own and the masked argument (`andi $s0, $s7, 0xFF`) is
  hoisted out of the loop. Helper calls alone in the draft are worse (1143 -> 2066).
- `lbu; sll 24; sra 24; sw` before a loop, tested inside it: the parameter is `s8`, not `u8` read as `(s8) p`.
- The loops are `for`s with the test's operand back in the test, and the arm that returns is two guards
  (`if (hit) return cell; if (D[cell] & mask) return cell;`); `mask & D[cell]` leaves one `and` the other way round (10).

From the helper form decomp-repair #6636 (`zero_flag_arm_inverted_test_as_guard_returns`, `signed_read_byte_value_parameter`,
`guarded_goto_hoisted_test_loop_for`) and the existing `override_store_split` give 2066 -> 1856 -> 1856 -> 15 -> 0. Writing the helper back
is on the repair list.
