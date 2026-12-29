---
title: a 32-byte Thumb function with swi 0xAB and 0x20022 is newlib's abort(), C with inline assembly (agbcc)
kind: finding
compiler: agbcc -O2, old_agbcc -O2
evidence: controlled
date: 2026-12-29
fix: set it aside as SDK code (`propose_change` with `set_aside_sdk`), naming abort; no plain C gives it, and it isn't hand-written assembly either.
---

What the function (or case) looked like and the exact compiler and flags:
A Thumb leaf in a GBA game's C runtime: `mov ip, r3; mov r3, r8; push {r3}; mov r3, ip; movs r2, #0x18`, a pool load of
0x00020022, `adds r0, r2, #0; adds r1, r3, #0; swi 0xAB; mov r8, r0; pop {r3}; mov r8, r3; bx lr`. Its odd save of r8
through r3 and ip looks written by hand, but the compiler wrote it: the unused result of the assembly went to r8.

The source change, and the measured result before and after (scores, the judge used):
The newlib source agbcc ships (`libc/arm/libcfunc.c`), `do_AngelSWI(0x18, (void *) 0x20022)`, whose body is
`asm volatile ("mov r0, %1; mov r1, %2; swi %a3; mov %0, r0" ...)`, compiled with agbcc -O2 and assembled, is all 32
bytes with the pool (byte compare against the game; the judge takes no asm). old_agbcc and -mthumb-interwork print the
same assembly.

How to tell it: its caller is `_sbrk`, just after it writes "_sbrk: Heap and stack collision". The same source file's
`isatty` (return 1) and `alarm` (empty) follow it. The same 32 bytes are in eleven other GBA projects on one computer.

Failed experiments that would otherwise be repeated:
An empty C function scores 1500. `needs_inline_asm` doesn't fit: it wants the rest of the function equal in plain C
first, and here the prologue exists only because of the assembly.
