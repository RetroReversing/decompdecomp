---
title: A nop in a branch slot before lui/addiu/ldc1 0x20(r) is -mno-split-addresses, and the library routine's C is in another project
kind: finding
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64 -mno-split-addresses
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: libultra and audio library code of one N64 game, whose own functions are plain
sn-n64-281. A sine routine (95 instructions) sat at 160 for weeks: the target has `bnez; nop; mul.s; lui; addiu %lo; ldc1 0x20(r)`, every plain spelling
puts the `lui` in the branch's slot. With `-mno-split-addresses` the address is one `la`, which no slot takes, so the `nop` stays. The table is then read
through a pointer local (`P = T; ((P[4] * xx + P[3]) * xx + P[2]) * xx + P[1]`): written `T[4]` the compiler forms `T + 0x20` and the other
offsets are negative. The best that scored lowest under the default flags read an uninitialised local to keep the slot free.

The source change, and the measured result before and after (scores, the judge used): isolated judge, then the app's record.
- Sine: 160 under the default flags, 2000 for that same source with the flag, pointer local 280, the square set before its first read 120, one local for
  the exponent field and the rounded quotient 40, then together 0: the narrowed series in one `f32` that both arms set, one `f32` for the scaled angle, the
  converted quotient and the cube, no `f64` copies, `n = c ? a : b` for the rounding. decomp-repair #6409's rules go from the saved best to 0.
- A sound event handler (271 instructions, a jump table through `$at`) set aside as not C (isolated judge only, reopening is proposed): 805, 645 with the flag, 0 when the quotients of two cases got
  one `s32` local instead of the `s16` one another case clamps into (`shared_quotient_wide_local`). `passes.py` showed why: the narrow local's quotient
  was block-local, local-alloc gave it `$s0`, and the voice pointer (first in global-alloc) had to take `$s1`.
- Saved bests, unedited, with the flag added: 1198 -> 373 (a VI manager's set-up), 2294 -> 1445, 605 -> 305, 630 -> 420; two others did not move.
- Three more functions needed no flag, only the published library source, which the user's other projects held as matched C: a low-pass filter's set-up
  180 -> 0 with the donor's text and only its name changed, a resampler 500 -> 0 (`1.99996f`, not the double: the pool word has 4 bytes), a scale matrix 1315 -> 0
  (`f32 mf[4][4]` with a pointer local for the two calls and direct element stores).

Failed experiments that would otherwise be repeated: the sine's edits one at a time after 40 (nothing, or 25 to 235); the table by name under the flag (2000);
one `s32` local for the clamps as well as the quotients in the handler (1595); float element stores through the matrix pointer (750).

What is controlled evidence and what is one function: each match is one function; that the flag built this library's objects is an inference from seven
functions' scores. Search other projects for a library routine by opcode sequence before spelling variants, whatever compiler matched it there.
