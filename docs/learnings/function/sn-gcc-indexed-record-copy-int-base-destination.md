---
title: record copies from an indexed array into a buffer slot addressed as integer on a block-local base (SN GCC 2.8.1)
kind: function
compiler: SN GCC 2.8.1
evidence: verified
date: 2026-12-24
---

A 121-instruction function copies nine doubles of each selected 0xC8-byte record of a ten-entry array into the next
0x48-byte slot of a buffer reached through a global pointer, then one more slot from a camera record.
`-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`.

- The target walks one pointer with an end pointer and no other stepped value: written as
  `for (i = 0; i < 10; i++)` with `array[i].member` at every read, strength reduction makes exactly that. A walking
  `p` in a `for` got an extra entry guard; a `do`/`while` on `p` got a second pointer 0x48 bytes on (2260).
- With the indexed loop, `dst = &buffer[n];` scored 10: `addu` with the base first where the target has the scaled
  index first.
- `{ s32 element_base = (s32)buffer; dst = (void *)(n * sizeof(*buffer) + element_base); }` at both slots matched (0).
- Not enough: `n + buffer` (10); `n * 0x48 + (s32)buffer` at both, fine in the loop but the second slot then loads the
  buffer's address after the scaling (60); the same through `*(s32 *)&buffer`, `&((T *)0)[n]`, an inline function
  (60).

The two spellings are one function's result. The rewrite of the destination is decomp-repair's
`element_address_int_base_local` rule.
