---
title: a pixel-format scaler's unrolled loops, the element read at each use, a float local for the field, a pointer local for the buffer
kind: function
compiler: IDO 7.1 (ido-7.1), -O2 -mips2 -G 0
evidence: observation
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: an N64 game's colour scaler for texture
buffers, 1688 instructions, `ido-7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul` (ido-5.3 scores the same,
`-O3` worse). A prologue picks an offset and a scale, then `switch (format) { case 4: ..; case 2: switch (bits) {4, 8,
16}; case 1: switch (bits) {4, 8, 16}; }`, each arm one loop over a `u8` or `u16` buffer that scales bit fields with
`(s32) (scale * field + off)`. uopt unrolled every loop (`andi n, 3` and a remainder loop, then four copies a pass; two
for the 16-bit colour arm), so m2c's draft is hundreds of `temp_*` locals and nobody had compiled a candidate (saved
best 163162).

The source change, and the measured result before and after (scores, the judge used), the project judge, whole function:
- written once from the target as plain `for (i = 0; i < n; i++)` loops, the element in a local (`p = pix[i];`): 80051;
- the element read at each use, `r = (pix[i] & 0xF800) >> 11; ..; pix[i] = (pix[i] & 1) | ..;`, no element local:
  59505. uopt then unrolls the colour loop twice, as the target does, and the prologue matches;
- the converted field in a float local, `h = (q[i] & 0xF0) >> 4; q[i] = (q[i] & 0xF) | ((s32) (scale * h + off) << 4);`
  (the target's `mul.s scale, h` operand order; written inline the operands are the other way round), and a pointer
  local for the buffer (`q = arg3; q[i]`, `pix = (u16 *) arg3;`; `arg3[i]` everywhere scores about 77000): 29295;
- the plain arms as `f = q[i]; q[i] = scale * f + off;` with a float local that is not one of the colour arm's: the
  value lands in `$f12` and those arms are register-only.
With every arm in that form the prologue, the colour arm and the two-fields-a-byte arm are exact (30615); two arms
written inline score 26175, the best so far. Not exact.

Failed experiments that would otherwise be repeated: about 700 spellings of the three arms still open (one field a
byte or halfword, and the two-nibble arm). Their target main loop keeps one float register a copy (`cvt.s.w $f22,
$f20`, then `$f16`, `$f14`) with the next pass's first product computed before the back edge, and the same temporaries
every copy (`andi $t8; sra $t5`, `sll $t2; or $t9`); ours keeps two float registers and the `mfc1` in one temporary.
None of these gives it: an `s32` or `u8` local for the byte or for the converted value (the loop changes, but uopt takes
`$t2` for it and the exact arms break), parameters reused as temporaries (the prologue breaks), a counter or pointer
of its own per arm, a `u32` counter, a count local, `while` and `do`/`while`, pointer walks (`*q`, `q++` in the header
or the body, an end pointer), casts of the conversion (`u8`, `s8`, `u16`, `u32`), `* 16` for `<< 4`, either operand
order of `|` and of `+`, the product or the sum in a float local of its own, a `double` local, declaration order and
scope, source line layout. Variable names and scopes change nothing at all.

What is controlled evidence and what is one function: one function, not matched; each step above was measured alone
and in combination on it. The unroll factor following "element local or read at each use" and the `mul.s` operand
order following the float local repeated in every arm of the function.
