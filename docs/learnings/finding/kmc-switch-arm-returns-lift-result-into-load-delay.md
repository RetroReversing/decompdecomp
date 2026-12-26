---
title: A `return 0;` in every switch arm lifts `li $v0` into the arm's load delay; `break;` and one return after the switch keep it out
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 241-instruction N64 state step: a `switch` on a halfword global (a jump table), each arm drawing rectangles and then
stepping the global (`lui; lhu; addiu; lui $at; sh`) and returning 0, the default clearing it and returning 1. The arms
share one merged tail. Every instruction was right but the merged step used `$v1` where the target has `$v0`, and the
default set `li $v0, 1` before its `sh $zero` where the target sets it after.

Why: with `return 0;` in the arm, the result's `li $v0, 0` is in the same basic block as the step, and the first scheduler
puts it between the `lhu` and the `addiu` (read in the `.sched` dump). `$v0` is then live across the addition, so the
temporary takes `$v1`. With `break;` the result is set in a block of its own after the switch, the arm's block ends
in the jump, and the temporary is free to take `$v0`. The final code looks the same either way: the target's `j; move $v0,
$zero` does not show which one the source had, only the temporary's register does.

Judge scores:

- `return 0;` in every arm, `return 1;` in the default: 80;
- the default's call in `do { } while (0)`: 20 (it fixes the default's order only, and is not needed);
- `break;` in every arm and `return 0;` after the switch, the default still `return 1;`: 0;
- the same with `G++`, or a `u8`, `s8`, `s16` or `u16` return type: 0 (none of them matters);
- `return 0;` in the arms with `G++`, or with an `s8` or `s16` return type: 80.

An earlier attempt with `break;` also moved the step itself after the switch (1110): the step stays in each arm.

Library rule: `switch_equal_returns_break_other_default` (decomp-repair #6378); `switch_zero_returns_break_tail` is the
case where the last arm returns the same constant.
