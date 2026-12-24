---
title: SN GCC 2.8.1 copy loops behind a `(src | dst) & 3` test are a builtin memcpy
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 108-instruction N64 frame-buffer exchange: a loop polling a structure field, then two 0x4B000-byte copies, each
written out by the compiler as `or; andi 3; beqz`, an `lwl`/`lwr`/`swl`/`swr` loop and an `lw`/`sw` loop, 16 bytes a
pass. `sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`.

The source change, and the measured result before and after (scores, the judge used):

Each copy is one `memcpy(dst, src, 0x4B000);` on pointers whose alignment the compiler does not know, and the poll is
`while (state.pending != 0) {}` on a `volatile` member of a typed structure: 0 at the first compile (the app's judge).
The m2c draft, which spells out both loops of both copies, scores 13835; with the loops as `__builtin_memcpy` and the
poll read `volatile` 1315, then 0 by `indexed_symbol_records` and `symbol_address_local`
(decomp-repair rule `m2c_alignment_tested_copy_arms_memcpy`).

Failed experiments that would otherwise be repeated:

The `volatile` alone changes no score while the symbol's address is not held in a register.

What is controlled evidence and what is one function:

One function.
