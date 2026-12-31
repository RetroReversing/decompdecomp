---
title: IDO visibility RLE loop keeps the input cursor in its argument register
author: decompdecomp
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-31
---

What the function (or case) looked like and the exact compiler and flags:

A 40-instruction N64 visibility-row decoder reads nonzero bytes literally and expands zero-byte runs. Its loop stops when the output cursor has advanced by the row length. The native function writes a shared 1024-byte output buffer and returns void. Its caller handles a null visibility input before calling it. The published Quake visibility decoder was a useful reference for the loop; its return value and null-input handling differ from this native function.

The source change, and the measured result before and after (scores, the judge used):

The saved candidate scored 2015 under its existing profile. A typed decoder with a separate local for the literal byte scored 880 with IDO 7.1 `-O2 -mips1` and the otherwise identical flags above. Writing the literal-copy arm in the published loop's shape, with the byte tested directly and copied while advancing the input cursor, produced an exact result under the IDO 5.3 profile above. The local exact judge and the app's trial and saved verdict all reported 0.

The first exact candidate defined the 1024-byte buffer as a function-local static. A correctness control replaced that definition with an external declaration of the same shared object, preserving the loop and buffer extent; it also scored 0. The shared declaration is necessary to represent the caller's access to the same object.

Failed experiments that would otherwise be repeated:

The typed decoder's separate byte local scored 880 under both IDO 7.1 `-O2` and `-O3` with MIPS I. Defining the output as a local static while retaining that local still scored 880. Those measurements do not isolate the compiler pass responsible for the register and scheduling differences.

What is controlled evidence and what is one function:

This is one verified match, not a general compiler rule. The local-static-to-external change is a controlled comparison on the exact loop and profile. The 2015 saved score used a different profile from the exact result; the 880 measurements and the exact result also use different compiler versions, so the scores alone do not isolate the loop change from the compiler change.
