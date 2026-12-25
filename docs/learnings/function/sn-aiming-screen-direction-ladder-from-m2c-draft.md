---
title: Aiming screen from m2c's draft: direction goto ladder, duplicated clamp body and an inline call taking the object (SN GCC 2.8.1)
kind: function
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32
evidence: verified
date: 2026-12-25
---

A 510-instruction N64 per-frame update of an aiming screen: input flags, an aim that steps by a table of doubles, clamps
and conversions. The saved best was m2c's draft, 3490 under `-mfp64` and 3420 under `-mfp32`. The target uses only even
float registers (`ldc1 $f2`, `mul.d $f0, $f2, $f4`, `trunc.w.d $f10`), which is what `-mfp32` gives, so that comes first.

Source changes, each measured with the app's judge. The second column is the exact source with only that change undone:

| change | undone |
|---|---|
| a halfword member stepped in its own arm, `p->x -= 5;` / `p->x += 5;`, not m2c's local and shared `goto` store | 1575 |
| `goto` ladder as `if (A) { if (d > 0) stop = 1; else d = -1; } else if (B) { ... } else if (d != 0) stop = 1;` (`bgtzl`) | 395 |
| a `(s16) G` store of a word global (`lw`, then `sh`) through a `static inline` setter with an `s32` value | 310 |
| `f64 T[]` for a table drafted as `s32 T[][2]` (`sll 3; addu; ldc1`) | 300 |
| `if ((d < 0 && lo > x) \|\| (d > 0 && lo < x)) { clamp }` for the body m2c wrote twice, with an if/else-if clamp | 290 |
| two stores to one record written as its members, not one of them to a symbol of its own (`swc1 $f0, 0x7c($a0)`) | 250 |
| `f(G, p->slot, code)` through a `static inline` wrapper taking `p` first | 240 |
| after `p->a = p->b;`, the next statement reads `p->a` | 175 |
| the repeated literal `4.0` as the `extern f64` the target loads (`lui $at; ldc1 %lo(D)`), as its matched neighbour has it | 50 |

The final source scores 0. The wrapper shows in the target as the object table's `lui` coming before the `lui` of the
global passed first (`lui $v1, %hi(TABLE); lui $s5; addiu $s4; lui $s0, %hi(G)`): the direct call builds G first.

decomp-repair #5572 has these as rules (`goto_shared_step_store_into_arms`, `word_pair_table_element_as_double`,
`goto_direction_ladder_if_else`, `float_symbol_past_record_base_offset`, `double_member_copy_read_back`,
`narrowed_word_global_store_setter`, `byte_member_argument_through_inline_call`, `double_literal_as_named_constant`,
`negated_or_duplicate_body_joined`, and a site of `clamp_or_comma_bound_if_chain`). In that order, with the existing
`conjunct_relational_mirror` last, they take the draft 3420 -> 1835 -> 1535 -> 1165 -> 915 -> 915 -> 605 -> 365 -> 315 ->
45 -> 25 -> 0.

What failed:
- The store past the record's base as `*(f32 *) ((u8 *) &B + 0x7C) = v;`: 3530 against 3420. The store then moves below
  the record reads after it; a member of a record view keeps its place (3170).
- The object table as a plain `s32 T[]` without the wrapper: 1790 against 600.
- The word global through an `s32` local before the store: 15, three registers exchanged. An inline getter for it: 15 too.

Verified: the exact source, and the rule chain from the draft. One function only: the table's reading of why each edit
matters comes from comparing outputs, not from the compiler's source.
