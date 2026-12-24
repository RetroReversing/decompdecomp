---
title: SN GCC 2.8.1: a symbol's offset added apart from %lo is an inline accessor; 0.0 by mtc1 pairs is -mfp32
kind: function
compiler: SN GCC 2.8.1 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32
evidence: verified
date: 2026-12-24
---

A 75-instruction N64 view setup that copies into a byte buffer inside a global and passes many doubles to a callee.
The target passes a `0.0` double as `mtc1 $zero, $f14; mtc1 $zero, $f15` and forms the buffer address as
`lui $a0, %hi(SYM); addiu $a0, $a0, %lo(SYM); addiu $a0, $a0, 0x2E`, twice.

The source change, measured with the app's judge. A plain typed rewrite (records for the view and the preset table)
judged 1435 under `-mfp64`, where `0.0` is loaded from a constant pool (`ldc1`). The same C under `-mfp32` judged 885:
the zero became the `mtc1` pairs, and only the two address additions differed (`%lo(SYM+0x2E)` folded). Passing the
address through a `static __inline__` accessor (`static __inline__ u8 *at(u8 *p) { return p + 0x2E; }`) judged 0.

Failed experiments that would otherwise be repeated: the buffer as a struct member (`blink.list`) judged 885, and a
pointer local set to the symbol at the function's head (`head + 0x2E`) judged 894. Both fold.

What is controlled evidence and what is one function: one function for both. The rewrite is decomp-repair's rule
`symbol_offset_inline_accessor`.
