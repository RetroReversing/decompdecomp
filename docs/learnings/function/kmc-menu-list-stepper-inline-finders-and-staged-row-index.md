---
title: A menu list stepper: searches as inline finders that return from the loop, and a byte row index in an s32 local (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

A 282-instruction N64 menu routine (KMC GCC 2.7.2 `-G0 -mips3 -mgp32 -mfp32 -O2`, the function's own profile, unchanged). It
steps a list position held behind an `s16 *`, forward or back by the buttons pressed, picks the entry's id from one of two row
tables and looks that id up in a table of 18-byte records, storing the record or `-1` through its second argument. The lookup
appears four times. The saved best (16993) had the searches as a macro with `out = -1` and `break`, row pointers and a `goto` tail.

The source change, and the measured result before and after (scores, the judge used):

Written once from the target with typed records (two matched callers gave the record type) and one `static inline` finder per
table, `for (i = 0; T[i].id != -1; i++) { if (T[i].key == id) { return &T[i]; } } return (Rec *) -1;`, then judged with
`fast_judge.py`; the app recorded the 0.

| source | score |
|---|---|
| first typed compile, `if (next == -1) { return 0; }` guards | 940 |
| the two guards as `if (next != -1) { ..; return 1; }`, falling to the function's last `return 0` | 140 |
| the byte global that picks the row held in an `s32` local before the test, `s32 k = B; if (T[A][k][*pos + 1] != -1)` | 0 |

- The found arm of an inlined finder is laid behind the nearest earlier jump, so an early `return 0` in front of the search
  attracts it. In the target it lay before `step = 0`: no `return 0` stood between. The copies' found arms are merged.
- Last four rows, `lui; addiu` of T ahead of the `lbu` of B: GCC expands `T + A * 4` before B, and T's address, kept for a later
  block, is ordered by the scheduler's tie break. An `s32` local makes B's load come first.

Each shape undone alone from the exact source: the searches as open loops with `out` and `break` 2405; the position cached in a
local (`cur = *pos; .. *pos = cur + 1; .. T[cur + 1]`) 2597; a row pointer local 1400 or 2307; an `s32` step 420; rows as
records whose only member is an array 925 (without the `s32` local).

The library now goes from the saved best to 0 with no hand edit: `statement_macro_expand`, `search_miss_default_inline_finder`,
`pointee_step_tested_ahead_read_back`, `typed_draft`, `shared_return`, `statement_slide`, `constant_local_narrow`,
`one_array_record_row_typedef_array`, `tested_row_byte_index_word_local` (the four rules are decomp-repair #7266).

Failed experiments that would otherwise be repeated:

- The last four rows: a `u8` local for the row index, a cast of the table, `*(T[A] + B)`, `B + T[A]`, `(*pos)++`, and a local for
  the row table all compile to the same 140. An `s32` local for the position 1305, for the position plus one 1505, a row pointer 795, an inline
  accessor 1505 to 2622, `extern u8 B[]` 920. The row sum in integer arithmetic, `(s16 (*)[10]) (B * 0x14 + (u32) T[A])`, is
  also exact.
- `single_use_inline` and `ido_spill_home_order` write `*pos` for the cached local after `*pos = cur + 1`, which reads one entry
  too far and scores better (a repair request asks for the guard).

What is controlled evidence and what is one function:

One function. The scores are exact-judge measurements. The order of expansion and the scheduler's tie were read in the
compiler's dumps for this function (`-dS`); where the found arm goes is read from the target and the two scores, not traced.
