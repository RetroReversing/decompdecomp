---
title: which compiler a target's symbol addresses and double halves rule out
kind: finding
compiler: KMC GCC 2.7.2, GCC 2.8.1 (-pm), SN GCC 2.7.2 and 2.8.1 (N64)
evidence: observation
date: 2026-12-25
---

Three things in a target's code rule its profile out before any C is written. Counted over the MIPS GCC functions of the
N64 games of one collection, by the profile each matched with.

**A symbol's address whose halves the compiler wrote** (`lui $v1, %hi(X); lw $a0, %lo(X)($v1)`, `lui $v0; sw $a0,
%lo(X)($v0)`, `lui $v1; addiu $s0, $v1, %lo(X)`: the base is neither `$at` nor the register being loaded). KMC GCC 2.7.2
leaves the address to the assembler, which uses `$at` or the destination: 5 of 113,057 matched functions have it. None of
10,749 matched under GCC 2.8.1's own port or SN 2.7.2's 0001 build do; 3 in 10 matched under SN GCC 2.8.1 do. So a KMC
profile on such a function is wrong: try SN GCC 2.8.1, then SN 2.7.2's 0006 build. Of 50 near-misses on a KMC profile, 36
were closer under one of them with their C as it stood, and 12 worse: that C had been tuned to KMC.

**A table's address in a register for one access** (`lui $v1; addiu $v1, $v1, %lo(T); addu $v0, $v0, $v1; sw $a0,
0($v0)`). KMC at -O2 folds the symbol into the access (`sw $a0, T($v0)`) whatever the C says: 55 of 106,843 matched. A
queue function stood at 200 under KMC and at 200 under SN 2.7.2 build 0004 (`-G8 -mips2 -O2`), where writing the shifted
index as an array made it exact. Equal scores: comparing them never points to the right compiler.

**A double in two 32-bit halves** (`mtc1 $zero, $f0; mtc1 $zero, $f1`, or `mtc1 $a3, $f10; mtc1 $a2, $f11` and then a
`.d` use of `$f10`). None of 32,946 functions matched under `-mfp64` has one; 982 of 128,323 under the 32-bit file do. Of
33 open functions on `-mfp64` that had one, 30 were closer with `-mfp32` as they stood and one was exact.

What did not hold up:

- `-fno-rerun-cse-after-loop` for a target that keeps one more register copy, or loads a value again, than our code: 25 of
  25 such SN GCC 2.8.1 near-misses scored the same with it. No sign for that flag was found.
- An IDO function standing in a C++ class table beside one matched as C++ (NCC): in the one game with such tables 493 of
  their 529 matched functions are plain IDO C, so the table says nothing about the front end.

`app/profile_probe.py`, `consoles/n64/profile_probes.py` and `app/fp_fingerprints.py` read the first three.
