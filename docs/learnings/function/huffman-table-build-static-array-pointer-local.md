---
title: huffman table build static array pointer local
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 440-instruction Huffman decoding-table builder from a public inflate implementation (the variant with a bits-per-level
stack `int lx[]; int *l = lx + 1;`), here with its counter, value, offset and table-stack arrays static. An N64 game,
SN GCC 2.8.1 with the flags above. The library source is known, so a typed rewrite from it beats tuning a machine draft.

The source change, and the measured result before and after (scores, the judge used):

Exact judge. The machine draft stood at 13601.
- Rewrite from the library source, every array indexed directly: 2841.
- The bits-per-level stack read and written through a pointer local initialised with it (`l = lx + 1`, or
  `l = D_X` with the assembly's address of element 0): 105.
- The last statement returns twice the condition: `return (y != 0 && g != 1) ? 2 : 0;` (the target has
  `sltu; sll $v1, $v0, 1`): 0. The bad-input returns are 6 and the out-of-memory return 1, not the library's 2 and 3.

Failed experiments that would otherwise be repeated:

- `return (y != 0 && g != 1) << 1;`: 120.
- Pointer locals for all five static arrays: 7724. A pointer local for any one of the other four: 3367 to 4970.

What is controlled evidence and what is one function:

One function. The select rewrite is the decomp-repair rule `return_compare_scaled_select`.
