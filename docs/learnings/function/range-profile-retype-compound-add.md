---
title: A KMC-range function was SN 2.8.1; typed records, then `x = a; x += b - c;`
kind: function
compiler: SN GCC 2.8.1 -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 231-instruction N64 physics step: one 0xC8-byte record indexed by a parameter (`ldc1`, `mul.d`, `add.d`,
`sdc1` into two 3-member stack vectors), two calls whose results pick a `c.lt.d` max/min blend. Its address range
gave it a KMC 2.7.2 profile; the match is SN GCC 2.8.1 `-G0 -mips3 -O2` (no `-mgas`, `-mcpu` or `-mfp64`), applied
to this function only.

The source change, and the measured result before and after (scores, the judge used):

- m2c draft with `M2C_FIELD` over a `char` table, under the SN profile: 2820 (isolated judge, same as the app's).
- Rewritten plainly (typed record array, two vector records, the unmatched callee given the parameter it receives in
  `$a0` instead of two junk floats): 30, six register rows.
- `sx = rec.base + (a - b);` written as `sx = rec.base; sx += a - b;` (both values): 10, then 0. The register that
  holds the loaded member is then the variable's own saved register (`add.d $f22, $f22, $f6`), not a scratch one.
  decomprepair `sum_compound_steps` finds both steps from the typed source.

Failed experiments that would otherwise be repeated:

- The project's full SN flag set (`-mgas -meb -mcpu=VR4300 -mhard-float -mfp64`) on the typed source: 1205, against 30
  with `-G0 -mips3 -O2` alone. Try the bare set too.
- `prove_chain` from the m2c draft stops at 2407 at its 400-variant cap; the retype is what it lacks.

What is controlled evidence and what is one function: one function, judged exact.
