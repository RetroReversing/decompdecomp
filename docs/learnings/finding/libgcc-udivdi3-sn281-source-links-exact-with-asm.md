---
title: libgcc's __udivdi3 from GCC 2.8.1's own source links to the ROM's bytes, with umul_ppmm as asm only
kind: finding
compiler: SN64 GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: controlled
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

A 353-instruction N64 routine (1412 bytes, no frame) that divides two 64-bit integers: three reads of a 256-byte table that
holds the bit length of its index (`0,1,2,2,3,3,3,3,4...`), `divu` steps, one `multu`. Dozens of games link the same body;
it is "libgcc build A" in `consoles/n64/sdk_assembly.py`. In three games it stayed open and cost agents attempts: it had
been found after the split, whose functions are read from bytes and record their jumps but not their data addresses, so
the table of known bodies refused it. The identity now reads the three `lui/addiu` pairs from the words.

The source change, and the measured result before and after (scores, the judge used):

- `__udivmoddi4` and `__udivdi3` from GCC 2.8.1's `libgcc2.c`, with longlong.h's `sub_ddmmss`, `__udiv_qrnnd_c`,
  `count_leading_zeros` and MIPS `umul_ppmm` (`multu` with `"=l"`/`"=h"` outputs), built outside the app with the SN compiler
  and assembler and linked at the function's address: all 1412 bytes equal the ROM's. So the routine is SDK code.
- The same text with the multiply in C (fast_judge.py): 280 as a union read by its members
  (`m.ll = (UDItype) q0 * d0;`, then `m.s.high`, `m.s.low`), 320 and 410 as a union copied into two words, 1365 and 1655 as
  a cast and a shift, 2825 as two products. The best before was 2890.

Failed experiments that would otherwise be repeated:

- The asm written as `multu; mflo; mfhi` in one statement (it was exact in an SN GCC 2.7.2 build,
  `finding/libgcc-udivmoddi4-umul-asm-is-sdk.md`): 4 words off here. This build is longlong.h's own form.
- 14 spellings of the product under five flag sets (`-mgp32`, `-mno-fix4300`, `-mfp32`, `-msplit-addresses`): 280 at best,
  and no set went lower.

Why C stops there: the target has `multu; mfhi $v1; sltu; mflo $t0`, two unrelated registers with an instruction between.
GCC's `umulsidi3` gives one 64-bit value, so its halves go to a register pair (`$a2`/`$a3`), and `umulsi3_highpart` clobbers
LO, so asking for each half gives two `multu`. Only the asm has two 32-bit outputs.

What is controlled evidence and what is one function:

Controlled: one text with only `umul_ppmm` swapped. The register pair is read from GCC's `mips.md`; it is not a proof that no C
exists.
