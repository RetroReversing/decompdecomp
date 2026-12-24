---
title: SN 2.8.1 record append: the scaled-fields tail is an inline helper over the record
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags: a 70-instruction N64 function that appends a
0x6C-byte record to an array behind a global pointer (0x50 bytes copied, then three of its floats scaled by a constant
and a u16 count stepped). The function was set to `-mfp64`; the target uses even float registers only, so it needs
`-mfp32` (saved for this function only).

The source change, and the measured result before and after (scores, the app's standalone judge):
- typed records, `D[i].member` subscripts with the count read once into `i`, a struct assignment for the copy;
- the scale constant is a float literal (`lui $at; lwc1`), not the pool word read as a symbol;
- the last step, 60 -> 0: the three products, the count bump and the three stores written as a `static inline`
  function taking the record's address. The same statements in place keep a `lui` one instruction early and the
  record pointer in `$a0`.
- the helper may take `void *` and offsets; the scale may be its `f32` parameter only when it is written
  `x = load; ... x *= scale;` (`x = load * scale;` in the initialiser leaves 30: two float registers swapped).
decomp-repair `scale3_count_inline_helper` (#5292).

Failed experiments that would otherwise be repeated: the helper taking three `f32 *` (1675), or a pointer to the three
floats as their own struct at offset 0x30 (1000-1020), since the target addresses them off the record; the same block
with a block-local record pointer and no helper (110-820).

What is controlled evidence and what is one function: one function, confirmed matched in the app.
