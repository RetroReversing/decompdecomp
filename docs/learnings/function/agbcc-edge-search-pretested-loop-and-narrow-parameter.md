---
title: agbcc a mask hoisted before the bound's spill is a pretested loop, and a compare order is a narrow parameter
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-28
---

A 154-instruction GBA mesh edge search stuck at 215 on register rows in the loop's set-up. The target masks a copy of a
high-register value with a constant (`mov r3, r9; movs r5, #0xC; ands r3, r5; str r3, [sp]`) and spills the bound after it;
the best had the constant and the value in each other's registers.

The change, two edits on the m2c draft:

1. The set-up is loop.c's work, not the source's. `n = LOAD; if (i < n) { v = x; m = 0xC; v &= m; copy = n; do { .. } while
   (i < copy); }` is `while (i < LOAD) { .. (x & 0xC) .. }`; a `for` gives the same bytes. 215 -> 100. In parts it is worse:
   the mask alone 260, the bound alone 426, both with the guarded `do` kept 375. In the `for`, the pointer steps before the
   counter (`e++, i++`); the other order is 60.
2. `cmp r1, r2` with its operands in each other's registers: the word local the draft copies an in-place shifted parameter to
   is narrow. `arg2 <<= 0x10; arg2 = (u32) arg2 >> 0x10; v = arg2;` is `u16 v; v = (u16) arg2;` (or `u16 arg2` read directly).
   100 -> 0. Only this parameter: the same edit on the next one alone gives 1344.

The first match came from the matched neighbour, a 94% look-alike: its typed source with one more test was 165 at the first
compile. Then `arg4 == e->side` for `e->side == arg4` and a `u8` local for the stack parameter, declared before the vertex
pointer so that it takes the lower stack slot: 0.

Rules: `thumb_guarded_loop_hoisted_bound_and_value_inline` (one more site) and `thumb_in_place_narrowed_parameter_local`
(decomp-repair PR 7827); the two take the saved best to 0. Seen on one function, the loop half also on its neighbour.
