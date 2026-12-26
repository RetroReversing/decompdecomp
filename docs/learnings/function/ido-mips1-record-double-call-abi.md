---
title: IDO MIPS I forwards a record double in two floating-point words
kind: function
compiler: IDO 7.1 -O2 -mips1
evidence: verified
date: 2026-12-26
---

The target was a short wrapper. After computing the outgoing pointer argument,
it forwarded an aligned pair of words in `$a2`/`$a3` and a second pair in two
adjacent outgoing stack slots, with the last `swc1` in the call delay slot.
The latter pair came from `lwc1` into an odd/even floating-point register pair.
The matched callee accepted a pointer and two doubles. The o32 ABI aligns the
first double to the register pair after the pointer, so the copy of the incoming
pointer in `$a1` served as a load base.

The inherited source passed the four words as separate arguments and scored 20.
Using an output field and two double fields of a single record preserved the
load base and floating-point register pair. The judge scored that source 600
with IDO 7.1 `-O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`
because it emitted `ldc1` and `sdc1` in place of the two word pairs. A raw-offset
double version at that same profile also scored 600, with a different base and
floating-point register. The all-family repair chain scored 57 variants and
kept the original score of 20.

Changing only `-mips2` to `-mips1` on the record version recovered both word
pairs. The app applied the exact profile trial and independently recorded a
score of 0. A register-only diff on the word-split source can therefore hide a
prototype error and an ISA-level mismatch.
