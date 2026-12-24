---
title: m2c unrolled block moves are record assignments
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mfp64
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags: an N64 save-record copy of 75 instructions,
`-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`. The target tests two pointers with `or; andi 3`, copies
16 bytes a pass with `lwl/lwr` or `lw` and then three words (a 0x94C-byte record with no alignment), and copies a second
0x1E0 bytes 16 a pass with `lw` alone (a record of words). The saved best (1085) spelled both as goto loops through a
packed one-word record.

The source change, and the measured result before and after (scores, the judge used): two assignments of records,
`*(BlockA *)(p + 0x20) = *(BlockA *)(p + 0x96C);` with `typedef struct { u8 b[0x94C]; }` and the same with
`typedef struct { s32 w[0x78]; }`, then the call with its one argument: 0 at the first compile (the app's judge).
From m2c's draft, the decomp-repair rule `m2c_unrolled_struct_copy_assign` gives 770, `target_call_arity` 105 and
`statement_into_next_block` 0.

Failed experiments that would otherwise be repeated: `memcpy((s32 *) d, (s32 *) s, n)` for the word-aligned copy still
tests the alignment (the cast of a `void *` gives no alignment), and a length written as a difference of pointer
locals calls `memcpy`; the length must be a constant and the aligned copy a record of words.

What is controlled evidence and what is one function: one function.
