---
title: a u16 index table read through per-iteration pointer locals is written as subscripts (SN GCC 2.8.1)
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

A 100-instruction loop that makes three calls per pass, each taking records picked by entries of a `u16` table
(`&records[T[i]]`, `&records[T[i + 4]]`, ...), stepping `i` by 4. The target holds `&T[i]`, `&T[i + 4]` and
`&T[i + 2]` in saved registers, computed at the top of each pass, which reads like three pointer locals in the source.

The source was plain subscripts: `for (i = 1; i < n - 1; i += 4) { f(&records[T[i]], &records[T[i + 4]],
&records[T[i + 2]]); ... }`. SN GCC 2.8.1 builds those element addresses itself. Judged 0 at the first compile.

The same plain source under the function's recorded KMC GCC 2.7.2 -O2 profile scored 4270, and the best saved
source there (pointer locals in `do { } while (0)` wrappers) scored 1560, so the profile was wrong, not the spelling.

Measured under SN, on controlled variants:

- the three calls through pointer locals (`p = &T[i];` ... `*p`): 1400;
- the same with the pointers written as subscripts, loop still a guarded `do { } while ((n - 1) > 1)`: 400 (the
  guard compares with the literal where the target compares with the counter's register);
- subscripts and a `for` loop: 0. A `do` loop whose guard names the counter's value in a local is also 0.

The record pointer's spelling did not matter here: `u8 *` or `s32` base plus `index * 0x48` and a 0x48-byte record
subscript gave the same bytes.
