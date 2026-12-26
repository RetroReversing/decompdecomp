---
title: Rows of a const record table are read by subscript, and two block shapes that name the source (SN GCC 2.8.1)
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-26
---

Four matches in one N64 game, all with fast_judge and then the app's judge. Each line is one edit on typed C that was
otherwise the final source.

- **A record table's loads rise above stores and above the prologue's `sw $ra`/`sw $sN`.** `extern const Row T[];` read
  as `T[i].m` at every use: 1905 -> 0 (41 instructions, a call with six members of one row). `Row *w = &T[i];` with
  `w->m` keeps the loads below the saves whatever is const (`const Row *`: 1905 unchanged); subscripts without the
  const table: 1635. In an 84-instruction warp routine const on the table alone: 1410 -> 0, one member read passing
  fifteen stores. Only a const *declaration* read directly sets RTX_UNCHANGING_P; the rest is the address, which cse
  shares anyway.
- **`beqz v1; blez v1, DEFAULT; beq v1,1; beq v1,2`** is a tree of four cases rooted at 0: cases 0, 1, 2 and a
  `case -1` that does what the default does. Without the `case -1` the tree tests 1 first: 1575 -> 0 (123 instructions,
  a state byte whose resting value is -1).
- **`addiu $v0, $zero, 5` right before the epilogue, with every check branching down to it,** is `goto invalid;` and
  `invalid: return 5;` after the last return. `return 5;` at each check merges into the last written one in the middle
  of the function: 1285 -> 0 (233 instructions, libultra's osPfsAllocateFile from the published source).

decomp-repair rules: `row_pointer_reads_const_table_subscripts`, `const_extern_read_table` (record tables),
`switch_empty_case_below_first` (`case 0` first), `repeated_error_return_end_label`.
