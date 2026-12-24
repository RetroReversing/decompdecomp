---
title: removing one record from parallel arrays: index sum inside the pointer, counter copied from the parameter
kind: function
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

A 138-instruction routine of an N64 game that removes entry `i` from four parallel record arrays (sizes `0x5C`,
`0x1C4`, `0x2C`, `0x2C`). Its frame is 8 bytes (`$s0` only), it keeps a separate register for each array's `i` and
`i + 1` address (`addiu $a1, $v1, 0x2C` then `addu $t2, $v0, $a1`), and each copy is GCC's block move.

The source that the judge accepted:

    D_count--;
    for (i = arg0; i < D_count; i++) {
        A[i] = *(A + (i + 1));   /* one struct assignment per array */
    }

Measured with the app's judge. Both edits are needed:

- `for (; arg0 < D_count; arg0++)` with `A[i] = A[i + 1]`: 4132 (saves `$s1`..`$s3`, offsets folded after the add).
- with only the local counter: 4047.
- with only `*(A + (i + 1))` (also `(&A[1])[i]` or `*(A + 1 + i)`): 250, register rows only.
- both: 0.

A saved source with hand-stepped source and destination cursors for each array scored 965 and no library step took
it further than 960.
