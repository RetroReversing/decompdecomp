---
title: a halfword shift held as s16, and converted terms staged in the finished loop counter (SN GCC 2.8.1)
kind: function
compiler: sn-n64-281 -O2 -mfp32
evidence: verified
date: 2026-12-24
---

An N64 routine of 206 instructions that picks a record and writes four doubles, SN GCC 2.8.1 `-G0 -mips3 -O2 -mfp32`
(the project default is `-mfp64`; with it the best source here scores 470, with `-mfp32` 0).

Source changes from a first typed rewrite of the machine draft (690 under `-mfp64`, 220 under `-mfp32`, judged by the
app's judge):
- `mtc1 $zero` for `x > 0.0` and the float registers: `-mfp32`.
- `range / 2` written in each use instead of a `half` local: 160.
- The default constant in an `else` arm (`if (bits & 0x200) want = 9; else {...}`), not before the `if`: 95.
- `bits = arg1 >> 5;` (`s16 arg1`) held in an `s16`, not an `s32`: the shift goes to `$a0` and is copied to `$s0`.
- `i = randRange(range) - range / 2; *out = x + k * i;` with `i` the counter of the loops above: the target subtracts
  into `$a0` and does `mtc1 $a0`. With the last two together: 0.

Failed: a separate `s32 offset` local for the four terms scores 40 (it takes `$v0`); `isFewer(bits = arg1 >> 5)` with an
`s32 bits` changes nothing.

The original reads an uninitialised local on the path where no flag bit is set; the source keeps that.

Controlled evidence: the two steps measured alone and together (135 -> 40, 135 -> 95, both 0). Rules:
decomp-repair `narrow_parameter_shift_local_s16`, `float_term_loop_counter_carrier`. One function.
