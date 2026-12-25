---
title: GCC 3.0 for the GBA, built for x86-64, writes zero float constants unless patched
kind: finding
compiler: GCC 3.0 (arm-agb), gcc-3.0-gba
evidence: observation
date: 2026-12-25
---

GCC 3.0 (the `gcc-3.0` tree of Coaltergeist/camelot-gcc @ 1197a54), configured with host x86_64-unknown-linux-gnu and
target arm-agb-elf, takes HOST_WIDE_INT for 32 bits (config/i386/xm-i386.h) while an rtx operand slot is 8 bytes.

Measured, `-O2 -mthumb`: unpatched, `return 1.5;` pooled as `.long 0x0, 0x0` and `x * 1e300` as `0x0, 0x8800759c`.
With each CONST_DOUBLE copied one HOST_WIDE_INT per slot (`_GCC30_EDITS`, toolchains.py): `0x3ff80000, 0x0` and
`0x7e37e43c, 0x8800759c`. Integer code is unaffected: 30 functions exact under the unpatched build stayed exact
under the patched one, and the two near misses kept their scores (25 and 1975).

The same edits make cse.c and simplify-rtx.c hash symbol names and label numbers rather than host addresses, as that
repository does for its 2.96 tree. No score changed on the functions above.

A build that only compiles integer code looks correct, so the install check compiles float constants.
