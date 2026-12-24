---
title: IDO -O2, a run-time stack buffer copied and zero-padded is __builtin_alloca, and its two frame homes are plain locals
kind: function
compiler: ido-7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-24
---

A 124-instruction N64 save writer: it rounds a length up to 32, takes that many bytes of stack, copies the caller's data
in, zeroes the rest and calls four pack-file routines. Several sessions took the buffer for a variable-length array, which
IDO refuses, and left the function at 2457.

**Symptom:** a `$fp` frame (`or $fp, $sp, $zero`), `addiu $t7, $v0, 7; addiu $at, $zero, -8; and; subu $sp, $sp, $t8;
addiu $t1, $sp, 0x20`, a copy loop unrolled four times after an `andi 3` remainder loop, and a zero loop that ends in an
`sltu`. After the calls `lw $t0, 0x5c($fp)` and `lw $t1, 0x60($fp)` come back into the registers the values had before.

**Source:** `size = f(n); buf = __builtin_alloca(size); for (i = 0; i < n; i++) { buf[i] = src[i]; } for (; i < size; i++)
{ buf[i] = 0; }`, with `s32 i, n` (an unsigned counter is not unrolled) and `u32 size`. A plain `alloca` is a call to an
unknown symbol, and the judge refuses the pragma.

**The last step (1797 -> 0):** the C at 1797 stored the size and the pointer in a record with the file number, because the
target has all three at `0x58..0x60($fp)`, and every home was then 4 bytes too high. They are three locals. A value kept in
a register and reloaded from the frame into the same register after a call is that register's own spill home, and IDO
gives homes in declaration order from the frame's top: `s32 dummy; struct { s32 w[8]; } state; u8 *buf; u32 size; s32 fileNo;
s32 i;` is exact at once. Permuting the declarations, `register` and other types for the pointer had not helped, since the
record's members and the locals behind them both held a home.

**From the m2c draft**, whose `sp60`, `sp5C`, `sp58` already name those homes (the app's standalone judge):

| step (decomp-repair #5277) | score |
|---|---|
| draft | 9671 |
| `ido_alloca_padded_copy` | 608 |
| `unset_result_tested_after_call` | 337 |
| `m2c_defaulted_parameter_in_place`, its new site | 20 |
| `ido_sp_frame_gaps` | 0 |

Each loop must stand on one line: with the zero store on a line of its own IDO puts it in the branch's delay slot
(`sb $zero, -1($a0)` after the step) instead of before the `bnez`.
