---
title: IDO's inlined sqrtf writes $f0, so a root in $f14 between two mov.s is hand-written assembly
kind: finding
compiler: ido-7.1 and ido-5.3, -O0/-O1/-O2/-O3/-g/-g3 -mips1/-mips2
evidence: controlled
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

A 4-instruction N64 leaf in an IDO game: `mov.s $f4, $f12; sqrt.s $f14, $f4; jr $ra; mov.s $f0, $f14`. A note guessed that it
was C with `#pragma intrinsic (sqrtf)`, which the app's source check refuses. Compiled outside the app, straight with IDO's
`cc`, the pragma does not give it.

The rule:

With the pragma, IDO expands the call as `sqrt.s $f0, $fN`: the root lands in the return register, as a call's result would,
and is copied from there. (One spelling of 25 differed: `a ? sqrtf(a) : sqrtf(a)` at `-g3 -O2` has one root in `$f2`.) Without it, `sqrtf` is a `jal`. What each form gives:

- `return sqrtf(a);`: `jr $ra; sqrt.s $f0, $f12` from `-O1` up (that is libultra's own two-instruction `sqrtf`).
- `register f32 r = sqrtf(a);` at `-O1`: `sqrt.s $f0, $f12; mov.s $f14, $f0; mov.s $f0, $f14` and an 8-byte frame. With a
  `register` copy of the argument first: `mov.s $f16, $f12; sqrt.s $f0, $f16`.

Failed experiments that would otherwise be repeated:

- 25 spellings (register, plain and reused locals, casts, `sqrt`, K&R parameters, inlined statics) at both compilers, eight
  levels, `-mips1` and `-mips2`: 800 compiles, none exact, and none with `sqrt.s $f14`.
- GCC (KMC 2.7.2, 2.8.1, SN 2.7.2 and 2.8.1, egcs 2.91.66) with `-ffast-math` at `-O1` and `-O2`: `sqrt.s $f0, $f12`.

What says assembly instead: the four lines as a `.s` (`mov.s; sqrt.s; mov.s; j $31`) through IDO's `cc -O1` or `-O2` give the
target, the `mov.s` moved into the slot. The leaf also starts at an address that is not a multiple of 16, straight after a run
of table-sine leaves already set aside as assembly, and the padding comes after it: IDO aligns each object's code to 16
bytes, so it is in their object.

What is controlled evidence and what is one function:

The register of the inlined root is controlled (the pragma on and off, one spelling at a time). That this leaf is assembly is
one function's evidence. See also `finding/fast-trig-in-place-temporaries-are-assembly.md`.
