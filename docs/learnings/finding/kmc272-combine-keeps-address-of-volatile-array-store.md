---
title: A store through a global's own address (`lui; addiu %lo; sb 0x0(r)`) is a store to a volatile array element (KMC GCC 2.7.2)
kind: finding
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: controlled
date: 2026-12-26
---

What it looked like: in a straight run of global stores one byte flag is written through a register that holds its
address (`lui $v1, %hi(G)`, `addiu $v1, $v1, %lo(G)`, `sb $zero, 0x0($v1)`), while its neighbours are written
`lui $at; sb %lo(G)($at)`. Three other functions that touch the same flag, one of them a wait loop, build its address
the same way.

The rule: an array element (or `*(volatile u8 *)&G`) is expanded with its address in a register. For a plain store the
address is folded back into the store; with a volatile one the `.combine` dump still has the register, and so does the
code. A scalar declared `volatile` has the symbol in the store from the start, so `extern volatile u8 G; G = 0;` changes
nothing.

Measured on a 127-instruction frame-buffer and thread setup (isolated judge, then the app): from 680,
`extern volatile u8 G[]; G[0] = 0;` 0, `*(volatile s8 *)&G = 0;` 0, `extern volatile s8 G; G = 0;` 680.

Failed experiments: about forty non-volatile spellings, all 680 or worse: a pointer local set early or late, `[0]` of a
plain array, an index just set to 0, a two-byte record, a bit-field, a chained store, a `do {} while (0)` fence, a
loop. `*p++ = 0; *p = 0;` does keep the register, but then the next byte is stored at `0x1(r)` (525).

The function's other two edits: a second name for the thread passed to two calls (`second_name_same_address`), and a mask
constant m2c passed as a second argument because it was still in `$a1`. From the saved best 1205 -> 795 -> 115 -> 0 with
decomp-repair `addressed_global_store_volatile_cast` and `mask_constant_stale_second_argument_dropped` (#6607).

One function's match; the volatile and plain forms were compared with everything else the same.
