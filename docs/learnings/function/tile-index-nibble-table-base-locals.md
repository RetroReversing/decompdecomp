---
title: a 2D table element by hand, with index, nibble and table base in locals (SN GCC 2.8.1)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2
evidence: controlled
date: 2026-12-24
---

A 62-instruction N64 tile loader picks a 0x8-byte slot of a `[][10]` table by `row` and `col >> 4`, then passes
`(col & 0xF) * 0x10` to a copy routine. Compiler: sn-n64-281 `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float
-mfp64` (the function's own profile). Judged with the app's judge.

The target masks the nibble in place before it loads the table's address (`andi $t0, $t0, 0xF; lui $a1, %hi(T)`),
keeps that address in its own register and adds it last (`addu $v1, $a0, $a1`).

Exact (620 from the m2c draft -> 0): three locals declared together around the address and the call,

```c
s32 index = col >> 4;
s32 sub = col & 0xF;
u8 *base = (u8 *) T;
slot = (Slot *) (index * 8 + row * 0x50 + base);
/* ... */
copy(slot->layer, 0, src, slot->row, sub * 0x10, 0x10);
```

Each part alone is not enough (from the draft): without `base` 60, without `index` 60, without `sub` 305.

Failed: `&T[row][col >> 4]` (660 with the rest of the function written plainly), the integer sum with `T` named directly
(415; 475 with the `* 8` inside the index local), `T` held in a local before the index and nibble (540), a
`T (*)[10]` local (465). `prove_chain --families all` stopped at its cap from the draft (620) and found nothing from
the plain 415 source.

Separately, in the same function: the `if (row == 0) ... else` ladder that picks `src` needs the `else` arm written as a
`||` ladder ending in the largest value; with `src = 0` set before the compares the register goes to `$t0`, not `$a2`.

The rule `tile_index_parts_base_locals` in decomp-repair does the three locals. Evidence is this one function.
