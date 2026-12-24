---
title: libgcc fixunsdfdi from library source
kind: function
compiler: sn-n64-281
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:
a 116-instruction double to unsigned 64-bit conversion in an N64 game, libgcc2's `__fixunsdfdi`, built as part of
the game. Signs: a 2^-32 multiply, three "convert with a 2^31 bias" blocks, `__cmpdi2` and `__floatdidf` calls, and
the high and low result words added with carry. Exact under SN GCC 2.8.1 `-G0 -mips3 -mgp32 -mfp32 -O2` (and
`-G0 -mips3 -O2`); the project's `-mfp64` profile scores 1185 on the same C.

The source change, and the measured result before and after (scores, the judge used):
libgcc2's own source, returning `unsigned long long`, with `(double)` casts where m2c wrote the libcalls. The app's
judge: saved draft 3670 under the 32-bit profile (4555 under the project's) to 0. decomp-repair's rule
`libgcc_fixunsdfdi_draft` does the rewrite from the raw m2c draft too (0).

Failed experiments that would otherwise be repeated:
KMC GCC 2.7.2 `-mgp32 -mfp32` scored 2165 (another name for each libcall, divide for the multiply).
`u64_to_double_fold` gives no child on the draft: the 64-bit value is already lost to a 32-bit local.

What is controlled evidence and what is one function:
one function. The float and signed siblings (`__fixunssfdi`, `__fixdfdi`) have the same kind of library source but
were not measured here.
