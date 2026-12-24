---
title: inline pair predicate through member pointer in goto search
kind: function
compiler: SN GCC 2.8.1
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:
A 55-instruction N64 function: for up to 15 entries (stop at an all-zero pair), search a table of 0x1C4-byte records for one whose two bytes at +8 equal the entry's. SN GCC 2.8.1, `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`.

The source change, and the measured result before and after (scores, the judge used):
The app's judge. The m2c draft (nested `goto` loops) scored 1734. Exact (0): both loops as `while (1)` with `break`, the cursor as `base + j * stride`, and the compare as a `static inline` predicate that reads the record pair through a local pointer:

```c
static inline s32 isSameBytePairAt(u8 *x, u8 *record, s32 offset) {
    u8 *y = record + offset;
    return x[0] == y[0] && x[1] == y[1];
}
```

The target loads the first record byte as `lbu 8($a2)` and forms `addiu $a1, $a2, 8` for the second: the local pointer gives that split. decomp-repair rule `m2c_goto_table_byte_pair_membership` (#5458) makes the whole change from the draft.

Failed experiments that would otherwise be repeated:
- Predicate taking `&record->id` (no local): 780. Taking the record and reading `r->id.a`, `r->id.b`: 485.
- The local pointer written in the loop body, without the inline function: 1770.
- Inner loop as a `for`: 2188. Draft with only the predicate: 1469 (with the `M2C_UNK *` cursor) or 1324 (`u8 *`); predicate plus structured inner loop: 1034.
- The older searched best (dead counters, one local reused as both counter and compare result) was not a faithful program; rewriting from the target was quicker.

What is controlled evidence and what is one function: the scores are controlled isolated compiles; the shape is shown on one function.
