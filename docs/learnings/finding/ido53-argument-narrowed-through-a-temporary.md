---
title: An argument narrowed through a temporary is IDO 5.3, not a source form of 7.1
kind: finding
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm (against ido-7.1 with the same flags)
evidence: verified
date: 2026-12-26
---

`f((u16) (g(2) + 3))` with a `u16` parameter:

```asm
addiu $a0, $v0, 3        addiu $a0, $v0, 3
andi  $t8, $a0, 0xffff   jal   f
jal   f                  andi  $a0, $a0, 0xffff
move  $a0, $t8
IDO 5.3                  IDO 7.1
```

Measured on a 23-instruction N64 function set to 7.1: the plain C scores 465 under 7.1 and 0 under 5.3.

Failed first: 41 spellings of the argument under 7.1 (a `u16` or `s32` local, casts before and after the sum, a mask, a
comma, `register`, a one-element array, unprototyped callees, a call through a pointer), each with four return types of
`g` and five parameter types of `f`: none below 465. So did `-g3`, `-O1`, `-O3` and `-mips1`.

Controlled: the same C under both releases. Counted: 788 of 13,056 functions matched with 5.3 have
`andi $tN, $aM, 0xff(ff)` and `move $aM, $tN` within three instructions, none of 52,843 matched with 7.1.
`app/ido_releases.py` reads it as a sign of 5.3 (`ARGUMENT_NARROWED`).
