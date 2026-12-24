---
title: KMC GCC: three written-out alignment-tested copy loops are three memcpy calls
kind: function
compiler: gcc-2.7.2-kmc
evidence: observation
date: 2026-12-24
---

A 122-instruction N64 rotation of a 0x800-byte buffer through a 0x200-byte stack buffer
(`gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`). Each copy tests `(src | dst) & 3` and takes a `lwl`/`swl` loop or a
word loop of 0x10 bytes a step. The saved best wrote the six loops out, with the end kept in a local.

`memcpy(sp, p, 0x200); memcpy(p, p + 0x200, 0x600); memcpy(p + 0x600, sp, 0x200);` is byte-identical: 6830 -> 0 on the
app's judge. decomp-repair `alignment_tested_copy_memcpy` now reads the end-local form too (PR 5317).

Failed: a length spelled as a pointer difference (`end - (p + 0x200)`) is not folded to a constant (5648).
