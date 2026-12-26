---
title: a header pointer stepped back in its own statement stays the base of later loads (8($t1), not -8($t2))
kind: finding
compiler: KMC GCC 2.7.2 -O2 -mips3
evidence: observation
date: 2026-12-26
---

A 104-instruction heap function takes the address behind a 0x10-byte block header and shrinks the block. The target reads the
header at entry off the parameter (`lw $a3, -0x10($t2); lw $v1, -8($t2)`), and two of its three arms read the same fields again
through the header pointer (`lw $v0, 8($t1)`, `sw $v1, 8($t1)`).

The source change: `b = p; b--;` for `b = p - 1;`. With the one-statement form the size loaded at entry was reused in the arms and
every access was rewritten to the `p` base; with the step they read through `b`. My reading of cse.c, not traced: the sum's own
register is an input of the step, so no equivalence `b == p - 0x10` survives it. Typed source with the one-statement form: 1535;
with the step: 0 (the app's judge). With it, the order at entry: size rounded into the parameter, pointer step, size read, next
pointer read (the two reads the other way round: 60).

Failed: every arrangement of the `if`/`else`, `switch`, `return`, `goto` and loop forms of the three arms with the one-statement
pointer (1945 at best). A label put in front of the two arms gives the loads again, but it also makes them load the 0xFFFFFF
mask again (1635), so a target that rereads memory and keeps a shared constant is not a block boundary.

One function, by comparing the outputs of variants. decomp-repair's `minus_step` makes this step; m2c's draft goes 5725 -> 0 with
the rules `m2c_flag_byte_size24_word_record`, `m2c_record_moved_through_frame_copy` and `m2c_scratch_pointer_webs_one_local`, then
`store_run_order`.
