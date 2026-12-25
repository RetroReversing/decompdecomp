---
title: A list screen's record walk: table symbol and limit held from the head, one pointer for a call's two reads (GBA)
kind: function
compiler: camelot-gcc (GCC 2.96) -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 153-instruction Thumb function that draws a
scrolling list through work-RAM routines (`ldr r4, =0x03000780; bl _call_via_r4`), then a loop over 0x24-byte records, and
its copy in the ROM's second half. The code is GCC 3.0's; it is recorded under the profile above. The saved best was 9545.
The table's address and the limit 0x9A are loaded before the first call and kept in high registers (`mov r8, r2`,
`mov r9, r3`, later `muls r3, r5; add r8, r3`, `cmp r7, r9; bge`).

The source change, and the measured result before and after (scores, the isolated judge; the app then recorded 0 for both
copies). The first draft had typed records, `long_call` externs for the work-RAM routines, the limit in a local set at the
head and the table as a literal address:

| step, each on top of the last | GCC 2.96 | GCC 3.0 `-O2` |
| --- | --- | --- |
| first draft, `while (p->kind != 2) { if (y >= limit) break; ..; p++; }` | 5060 | 4915 |
| the table by symbol, `Item *p = D_02010030;` | 5170 | 5075 |
| `if (p->kind != 2 && y < limit) do { ..; if (y >= limit) break; p++; } while (p->kind != 2);` | 4415 | 4320 |
| `g = G; f(.., g->a, g->b - 1);` for a call that reads the pointer global twice | 945 | 0 |
| the record size in a local, `p = (Item *)((u8 *)p + top * size);` | 0 | not tried |

- The symbol is worse by itself and needed: a literal address is propagated to the sum, so nothing holds it from the head.
  In the saved best's own shape, literal against symbol is 4075 against 265 with the limit and size locals in place.
- The one pointer for the call decides more than its own rows. Read twice, the global's address and the member offset
  swap `r4` and `r5`; then a register below r8 stays free for the record pointer, and the whole prologue changes with it.
- The record size is a lever for judging 3.0 code under 2.96, which writes shifts and adds for a size it can see.

Failed experiments that would otherwise be repeated: `-fno-gcse` changes nothing in the second, third and last rows (not tried on the others). The order of the clamp's
arms (`if (top >= 0) .. else` or `if (top < 0) .. else if`) changes nothing. From the saved best, one pointer local set again
after the call for the next reads leaves 265; reads through the global itself, or a local of their own, give 0.

decomp-repair: `thumb_record_walk_table_symbol_and_limit_head_locals` (#5788; 6145 -> 265 from the saved best's shape with the
work-RAM calls written as `long_call`), then the existing `local_web_split` (0). `thumb_work_ram_thunk_call_long_call` still
pairs the wrong address with some of these calls, which is on the repair list from another function.

What is controlled evidence and what is one function: every row is one edit on one function's source. Why the free
register follows from the pointer local was read from the registers, not traced in the dumps.
