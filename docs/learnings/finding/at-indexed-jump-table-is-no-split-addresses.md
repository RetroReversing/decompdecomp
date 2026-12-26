---
title: A jump table indexed through $at under SN GCC 2.8.1 is -mno-split-addresses
kind: finding
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64 -mno-split-addresses
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: an audio library filter's parameter switch (48
instructions, the shape of libultra's `alResampleParam`) in a game whose other functions are plain sn-n64-281. The dispatch is `sll $v0, $a3, 2;
lui $at, 0x10; addu $at, $at, $v0; lw $v0, 0x2330($at); jr $v0`. With split addresses (the default) GCC 2.8.1 writes `lui; addiu %lo; sll; addu;
lw 0($v1); jr`: one instruction more, and the subject and the parameter copy trade registers.

The source change, and the measured result before and after (scores, the judge used): no C trick, the plain switch with its case
labels read from the ROM's table (1, 4, 7, 8, 9; the rest default). Isolated judge: 510 under the project's flags, 0 with
`-mno-split-addresses` added, 0 also with `-mgp32 -mfp32 -mno-split-addresses`, and 0 under sn-n64-272-0001 `-G0 -mips3 -O2 -mgas -meb
-mhard-float`, which is the profile the app's match records. Two open functions of the same library, saved bests unedited:
365 -> 355 and 6551 -> 4236 with the flag, but 2165 and 12402 under 272-0001; a fourth one was already matched with the flag.

Failed experiments that would otherwise be repeated: a computed goto through the raw table address (70), an `extern` table (510 to 1385), sn-n64-272-0004 and -0006 (510), gcc-2.8.1-pm (300).

What is controlled evidence and what is one function: one match, three supporting functions of one library. That the library was
built with 2.8.1 and this flag, not with 2.7.2, is an inference from those scores: a small function can be exact under both. The
app does not probe the flag yet (repair list 1798246790-a5ba).
