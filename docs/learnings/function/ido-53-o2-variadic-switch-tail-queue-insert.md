---
title: IDO 5.3 -O2 queue insert with a variadic tail: limits read from one record, a double va_arg that tells 5.3 from 7.1
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

`aero-fighters-assaul/func_8020672C` (302 instructions, recorded as `ido-7.1`, saved best 3611): adds a draw to one of two pending lists,
chosen by the sign of its first argument, works out the terrain cell it lies in, then reads its variadic tail in a `switch` on the kind.
m2c's draft has the tail as fixed parameters (`s8 arg6, s8 arg7, s16 arg8`) and rounds `&arg6` again in every case. The matched
callers pass 6, 7, 9 and 12 arguments, which gives `(s32, f32, void *, s32, f32, f32, ...)` and the meaning of each case.

The source change, and the measured result before and after (scores, the judge used):

Written typed from the target and the matched queue drawer's record, with the comma form of `va_arg` for words and the IRIX three-way
macro for doubles (`fast_judge.py`, the last one confirmed by the app):

| source | ido-7.1 | ido-5.3 |
|---|---|---|
| first typed source | 3095 | 3115 |
| no second argument in the report call; the cell's column, then its row, in locals of their own | 1105 | 915 |
| both limits as members of the game's record of limits (`gPoolConfig.nDLater`, at 0x30 and 0x32) | 190 | 0 |

- **The compiler:** in the double `va_arg`, `and $t1, $v0, $at; addiu $v0, $t1, 8` (a fresh temporary) is IDO 5.3; 7.1 writes
  `and $v0, $v0, $at; addiu $v0, $v0, 8` from the same C. It is the 190 that stays under 7.1.
- **An address built twice** (`lhu $t0, %lo(G)($t0)` in the test, then `lui $a2; addiu $a2, $a2, %lo(G)` for `check(n, "..", &G)`): `G` is
  a member at a non-zero offset of a bigger record. As a global of its own IDO keeps `&G` in `$a2` for both.
- **Two quotients in `$v1` and `$a0` before a `multu`:** two named locals, the column first.
- **`sltiu $at, $t3, 5` over four cases with code:** the source has an empty `case 5:`; without it IDO compares label by label.

m2c's untouched draft goes to 0 by library steps alone (bold: decomp-repair #5816):

| step | score |
|---|---|
| draft | 9999 |
| **`m2c_variadic_tail_switch_va_arg`** | 7690 |
| **`tested_halfword_limit_pair_neighbour_read`** | 4630 |
| `switch_empty_case` | 2540 |
| `constant_store_unsigned` | 1370 |
| **`m2c_table_entry_count_step_postinc`** | 410 |
| **`ido_grid_cell_quotients_column_row_locals`** | 25 |
| `m2c_pointer_table_sum_field_index` | 0 |

Failed experiments that would otherwise be repeated:

- The limit as a plain `u16`, an array, a one-member record (offset 0), `const`, `volatile`, an extern declared again in the block, a cast on
  the address, an unprototyped, `void` or `s32 *` callee: all 915. Any spelling that makes the read and the address different expressions
  is exact: the member of the bigger record, or the neighbour's symbol, `(&B)[-1]`, which is what the library's rule writes since a rule
  can't look up the record's symbol.
- `tested_halfword_address_argument_second_name` gives no child once the symbol has a name of its own, and with two limits it writes the
  first one's address for both.

What is controlled evidence and what is one function:

One function. The 5.3 against 7.1 pair and the limit spellings differ in nothing else.
