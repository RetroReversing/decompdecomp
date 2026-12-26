---
title: A sound bank loader whose ROM boundaries have two names each
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 58-instruction loader of three ROM blocks. The target forms two ROM addresses twice (`lui; addiu` each time), and saves no
register for them.

- m2c dropped the second argument of two calls (`lui $a1, %hi(D_H); addiu; jal f; move $a0, $v0`), a segment's address.
- Giving them back is worse (982 -> 1247): the address also ends the size of the load above, and cse keeps it in `$s0`. The
  source had two linker symbols there, one segment's end and the next one's start. Written with the address in eight
  digits (`D_000619D0` beside `D_619D0`) for one of the two uses, 0.
- Two earlier agents stopped at the missing arguments because the score rose. Control flow spellings changed nothing.

decomp-repair rules `m2c_loaded_block_call_missing_segment_argument` then `rom_address_difference_second_name`
(extended to an end without a cast): 982 -> 882 -> 0.
