---
title: A block copy through $at decides IDO 5.3 over 7.1: 52 of 52 matched functions, none of 2,273 on 7.1
kind: finding
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
families: [m2c_aligned_memcpy_record_copy, ido_scaffold_temp_strip, ido_sp_frame_gaps]
---

## Case

A 394-instruction N64 results screen (quads, text, two loops), kept as m2c's untouched draft at 2294 under
`ido-7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`. The draft had `M2C_MEMCPY_ALIGNED(&spA8[0], &D, 0x78)`;
the target copies the table with `lw $at, 0($t6); ...; sw $at, -0xC($t0)`, three words a pass.

## Source change and scores (exact judge)

1. The copy as one record assigned whole, `spA8 = *(Table *) &D;`, the passed matrix sized `[16]`: 392 under 7.1, 62 under 5.3.
2. m2c's entry copy of the parameter (`arg0 = arg0_in; arg0_in = 0;`) dropped: 334 under 7.1, 4 under 5.3. The 66 register rows left
   under 7.1 are the copy's temporaries and every `$tN` after them.
3. Two more declared words below the matrix (the frame is 8 bytes short): 0 under 5.3.

No new rewrite is needed. Under 5.3 the library goes from the draft to 0 alone: `m2c_aligned_memcpy_record_copy` 64,
`ido_scaffold_temp_strip` 3, `ido_sp_frame_gaps` 0.

## Rule

`lw $at, a(rX)` followed within four instructions by `sw $at, b(rY)`, neither base `$at`, is IDO 5.3. Counted over one game's functions, the
target's code against the recorded profile:

| functions | with the sign | without |
|---|---|---|
| matched under 5.3 (stock, four-case tables, C++) | 52 | 286 |
| matched under 7.1 | 0 | 2218 |
| matched under 7.1's C++ front end | 0 | 55 |
| matched under 6.0 (four-case tables) | 0 | 13 |
| open, on the 7.1 profile | 32 | 157 |

Look for it before any spelling: `grep -E '(lw|sw) +\$at, '` in the function's listing. Its absence says nothing.

## Failed experiments

- The same source under 7.1: 334, whatever the declarations. Seven earlier claims worked on the copy's spelling (word loops, 30 assignments:
  9518) under 7.1.

## Scope

The scores are controlled on one function. The table is a count over one game; `ido53-units-inside-an-ido71-game.md` has the sign at
`-g3 -O1 -mips1` in another. Why the two code generators differ is not known: IDO has no public source.
