---
title: Script interpreter instructions typed once: tagged values, a status local, and small loop shapes (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

A family of N64 bytecode handlers (79 to 291 instructions), `func_800A2A5C`, `func_800A2C24`, `func_800A3118`, `func_800A8D30`, `func_800A0D98`. Best scores
in the hundreds and thousands went to 0 once one of them was written with types; the others were the same source with the operator changed.

- Tagged values: `typedef union { s32 i; f32 f; } Val;` with a `u8` tag each, passed by value (`f(vm, tag, val)`), and a `u8 type` for the result's tag, so
  that 0x10 is loaded again for a compare beside it (2622 -> 0, 1835 -> 0). `r = 9;` before the type test:
  finding/kmc-dead-failure-code-keeps-the-arms-status-clear.md.
- The operand loaded first in the target is written first: `v2.i >= v1.i`, not `v1.i <= v2.i` (20 -> 0, 7 -> 0 with the float compare).
- The same tail as nested ifs or as early returns differs by whole rows: 20 against 220, and once only a mix was exact (`if (r != 0) return r;`, then
  `if (r == 0) { .. }` nested: 100 -> 0, one more reference to r puts it above another local in global.c's order). Try the four mixes as a grid.
- A pointer that is either the value itself or a fresh copy is set in both arms, its "free it" flag after the call (275 -> 100).
- The dispatch loop: `while (1) { switch (*p) { case K: r = f(vm); break; .. default: continue; } if (r != 0) return; }` (484 -> 0). `r = 0` in the default 310,
  before the switch 13935.
- A u8 count against its wrap: `n = *p++; while (--n != (u8) -1) { .. }` (`n-- != 0` 2728, this 0). A block that returns from inside the loop is written
  there: loop.c moves it above the loop, to the first barrier, and only when the checks above it are early returns (1570 with the nest).

Also in this session: a wheel height test (91 instructions) was 0 at the first compile with `Vec3` records, the product in a third vector copied back and
then scaled in place (`d.x = t.x; .. d.x *= 100.0f;`), from a saved best of 565.

Library: decomp-repair rules `dispatch_loop_unset_result_kept`, `wrapped_byte_countdown_predec_while` (626 -> 6),
`status_nest_loop_exit_block_into_its_goto` (6 -> 0). Scores are the fast judge's; the zeros are recorded by the app.
