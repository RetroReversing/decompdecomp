---
title: A menu loop written from the target, s16 locals for an s8 result, one breaking test an exit, a u8 accumulator over u8 callees
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function looked like: a 186-instruction N64 menu loop (a table of `{callback, flag}` records counted by a
loop, one input read a pass, three button tests that leave with 0 or 1, then a save check), its saved best at 4306
from m2c's draft. All ten saved registers and calls everywhere, so nearly every row was a register row.

The source change (isolated judge, then the app: matched, 0). Written once from the target with typed records it was
1443 at the first compile, then 210, 10 and 0:

- `sll $v0, $v0, 24; sra $s2, $v0, 24` on the call's result, `sll; sra` by 24 again before a later `s8` argument, and
  `sll $v0, $s5, 16` on the value kept for the next pass: the callee returns `s8`, both locals are `s16`, tests plain
  (`t != 0`, `prev == 0`). An `s8` local makes the second extension go (1443 -> 210 with it; in the saved best alone
  4306 -> 2500; an `s32` local 552).
- The table's callback read once into a local at the top of the pass; it lives across the call before `jalr`.
- "May the buttons be read yet" as a `static inline u8` with a `return` for each arm; its second `return 1` is the
  target's `j; li $v0, 1` beside another `li $v0, 1` (210 -> 10). `if (!busy) return 1;` first turns the branch (330).
- Each exit is a test of its own that sets the result and breaks, the redraw once at the loop's end, not the negated
  ladder with a copy of the redraw and `continue` in each arm (4306 -> 3256 alone).
- `andi $v0, $s0, 0xff` after the third `or $s0, $s0, $v0`, where ours had `andi $s0, $s0, 0xff`: the accumulator is
  `u8` and so are the three callees' returns. Either alone leaves the tie (10; the callees alone 505), together 0.

Failed experiments: an initialised accumulator, an `inline` function round the three calls (returning `u8`, `s32` or
nothing) all 10; one expression `f() | g() | h()` 150, an extra saved register. Reusing the menu index's `s16` as the accumulator is also
exact, so the match does not prove the `u8` callees.

From the saved best the library reaches 0 alone with decomp-repair #6980's rules:
`signed_byte_result_shift_test_s16_locals` 2500, `const_extern_read_table` 1850,
`loop_exit_ladder_copied_tail_as_breaks` 795, `flag_default_else` 90, `masked_read_word_local_byte` 90,
`m2c_call_or_chain_u8_callees` 80, `run_weight_scope` 0.

One function; each step's score with it left out of the finished source was measured (s8 locals 1826, the ladder 1171,
the helper 710, the callback local 540, the word result 510, the word flag 200).
