---
title: KMC GCC menu loop whose two cursors take one shared halfword step, and the order of its flag resets
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-26
---

A 230-instruction N64 menu loop with a confirm box (saved best 4263). Written from the target as `while (1)` over a table of
`{ function, u16 text }` records, with an inlined `u8` predicate for the "input released" test, the first compile judged 620.
Every row left was a register:

- `if (x < 0) { v = 1; } else { v = x < 2 ? x : 0; }` for the nested conditional: 620 -> 165.
- the flag cleared after the arm that returns, not before its test: 165 -> 85. The flag is then live for two instructions
  less than the counter, which reverses their priorities (0.239 against 0.241).
- the cursor's `= 0` written after the setup calls (the delay slot of an earlier `jal` still gets it): 85 -> 15.
- `step = f(0); x = v + step;` in both arms with one `s16 step` for an `s8` callee: 15 -> 0. global.c merges the register
  preferences of an insn's result and of the operands that die in it, so the shared pseudo hands the first sum's `$a1` to
  the second one, which took `$a3`. An `s8` or `s32` step, or the step assigned inside the sum, stays at 15 or is worse.

decomp-repair: `signed_byte_call_result_halfword_step_local` (15 -> 0); the library found the other steps by itself. One
function, no controlled test.
