---
title: m2c goto drafts at 620-1380 were exact from one typed rewrite: a returning switch, a retry-loop switch, a flag-stopped for (KMC GCC 2.7.2 -O2)
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

Three N64 functions of 77, 117 and 76 instructions whose searched m2c drafts had stalled at 620, 1380 and 890. Each was
written once from the target with typed records. The first and third were exact at the first compile, the second at its second. All were
accepted by the app's judge under the project's own profile.

**1. A collision callback, 620 -> 0.** The target tests `beq` 5, `sltiu` 6, then `beq` 2 or `bne` 0x10. That is a
three-case `switch` whose arms return, written in the order 0x10, 2, 5, with one `return 0` after it. The draft had the
range test twice and a second, unreachable copy of the 0x10 arm. The gotos between its arms do not matter.

**2. A stage set-up, 1380 -> 0.** The first typed rewrite scored 2045; its rows showed the target reading a global pointer
again right after storing it through another pointer, and loading three global pointers after the stores before them. The
globals are record members (`extern struct { T *p; } G;`), so GCC's alias rule keeps the order. That one change was exact.
From the draft it takes five edits, most of them no better alone:

| edits on the draft | score |
|---|---|
| globals as record members only | 1390 |
| `goto` copy loop as a 0x40-byte struct assignment only | 1500 |
| offset scan as `for (i = 0; !fail && i < n; i++)` with subscripts only | 1175 |
| the `for` and the struct assignment | 815 |
| all three | 390 |
| and the sub-record's first field stored through its own pointer | 240 |
| and its three zeroed words as members of a record | 0 |

`bnez $flag` before a loop although the flag was just set to 0 is the first half of the loop's `&&` test; m2c folds it to
`if (0 == 0)`.

**3. A controller pak retry loop, 890 -> 0.** `slti -1; slti -3; li -7; beq` is a `switch` on a result code: case 0
breaks or falls into -7, -3 and -2, and `default` calls the error handler. The loop is
`while ((r != 0) & (r != -6))`, with `&` and the test written in the condition. With m2c's `w = r != 0;` kept before the
condition the same switch scores 1170, because `w` is then known to be 0 or 1 and GCC folds the `and`.

What failed: tuning the drafts. `prove_chain.py --families all` took the first from 620 to 600 in 400 judged variants, and
earlier agents spent several sessions on the third.

Controlled: from each saved draft, decomp-repair now reaches 0 without a hand edit, by
`compare_pivot_return_ladder_switch` (620 -> 0); `goto_flag_stopped_offset_scan_for`, `block_move_struct_assign`,
`global_struct_wrap`, `base_field_store_through_offset_pointer`, `inferred_record_layout` in that order (1380 -> 1175 ->
815 -> 390 -> 240 -> 0); and `retry_loop_result_ladder_switch`, `frame_copy_local_fold` (890 -> 110 -> 0). The reason given
for the folded `and` is read from the output, not from a compiler dump.
