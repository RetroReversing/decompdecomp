---
title: a spilled local set from $a2 instead of $t8 means a second call takes the value too
kind: finding
compiler: SN GCC 2.7.2 (sn-n64-272-0006) -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

The last three rows of the same drawer (15): `lw $a2, 0x2C($a1); ..; sw $a2, 0x1C($sp)` in the target, `$t8` in ours. The value is an
index with a stack home, passed as the third argument of a method call in the loop. The other arm calls the same method with
two arguments, as m2c wrote it.

`$t8` is reload's own choice for a spilled variable; `$a2` is an argument register given to a value that lives into a call. The
other arm passes the index as well: it is still in `$a2` there, so no instruction shows it.

The source change, and the measured result before and after (scores, the judge used):

The third argument added, and `g = c->t[c->n]; i = c->n;` for `i = c->n; g = c->t[i];`: 15 -> 0. Rule:
`indirect_call_index_argument_every_call` (decomp-repair #6231).

Failed experiments that would otherwise be repeated:

The argument alone 1150; the order alone 15; an `s16` index about 1000.

What is controlled evidence and what is one function:

One function. Two of the drawer's earlier rows came from numbering: a local declared after a sum loses an allocation tie to it (75 -> 15).
