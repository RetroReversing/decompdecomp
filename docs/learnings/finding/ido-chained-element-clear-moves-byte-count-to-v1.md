---
title: A chained clear of three array elements beside a byte count puts the count in $v1 instead of $v0
kind: finding
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: controlled
date: 2026-12-25
families: [literal_store_pair_chain, search_element_in_later_pointer]
---

What it looked like: a 259-instruction N64 convex-hull walk (`func_80207C20` in `aero-fighters-assaul`, matched 0). The
first block reads a byte count, clears an `s32 used[5]` and enters a loop IDO unrolled by four. One register was left:

    target                 ours
    lbu   $v1, 0($t8)      lbu   $v0, 0($t8)
    blez  $v1, ...         blez  $v0, ...
    move  $a3, $v1         move  $a3, $v0
    andi  $v0, $v1, 3      andi  $v0, $v0, 3

The five clears are `sw $zero` in both, in ascending order.

Source change: `used[0] = 0; used[1] = 0; used[2] = 0;` -> `used[0] = used[1] = used[2] = 0;`, the other two left as
statements: **20 -> 0**. Measured on the exact source with only the clears changed:

| clears | score |
| --- | --- |
| five statements | 20 |
| 0-2 chained (3 and 4 as statements or as a pair) | 0 |
| 1-3 or 2-4 chained, ascending | 0 |
| 0-1 and 2-4 chained | 0 |
| four chained | 1040 |
| all five chained | 1436 |
| `used[4] = used[3] = used[2] = 0` | 2 (two stores swapped) |
| a `for` loop | 6501 |

So a chain of exactly three did it here. Why three and not four was not traced in uopt; the table is the evidence. The
chain is one spelling that gives the bytes, not proof of the original text.

What does not move it (20 each): dead assignments, the order of the count, minimum and index, comparisons with casts, a
signed count of the same width, a count reused at the end. Reading an inlined function's result in the block
(`best = zero();`) gives the four rows too (see `ido-inlined-getter-result-makes-v0-busy.md`) but splits the block: 2468.

Also needed in this function, each measured by undoing it alone:

- the count as `u8`, not `s32`: 1393 -> 0 (`wide_local_to_halfword` finds it);
- `if (used[i] != 0) { continue; } else { .. }` as the inner loop's whole body, not `if (used[i] == 0) { .. }`: 40 -> 0
  (`statement_scope_weight` finds another spelling);
- the search's element held in the pointer that is set right after the loop (`cur = points[j]; if (cur->x < min)`),
  not read twice: 1540 -> 0 (rule `search_element_in_later_pointer`);
- the zeroed locals as `= { 0, 0, 0 }` initialisers: `cfe` copies them from a zero data block, which m2c drafts as word
  copies from a global.

IDO 5.3, not 7.1: the project's 7.1 profile scored 415 on a source that was 20 under 5.3.
