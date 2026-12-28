---
title: GCC 2.95.1 builds Battle for Naboo's engine and game code
kind: finding
compiler: GCC 2.95.1 + ASN64-style assembly
evidence: observation
date: 2026-12-28
---

Flags: `-G0 -O2 -mips2 -mgas -msplit-addresses -mno-abicalls -fno-pic -fstrict-aliasing` with `-mcpu=r4000` or
`-mcpu=4300` per source file, cc1's assembly rewritten by fzurita/n64-bfn-decomp's wrapper (b7fa476), then GNU as `-O0`.

Measured: all 263 of that project's source files built on macOS arm64; 1,963 of 2,213 compared functions were byte
for byte the ROM's (relocation fields masked). Through the app's judge, 31 of 40 open functions matched.

Failed: SN's ASN64 2.56 itself cannot read this compiler's `%hi`/`%lo` (`-msplit-addresses`) output.

The Mac build needs `--host=i386-pc-linux-gnu` (the 1999 configure knows no darwin), `sys_nerr` removed from
libiberty's `strerror.c`, and the insn generator pointers declared without `...` (else cc1 segfaults on Apple arm64).
