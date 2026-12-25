---
title: Which IDO release built a function shows in its own instructions (record copies, temporaries)
kind: finding
compiler: ido-5.3 / ido-7.1
evidence: controlled
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: functions of N64 IDO games searched under
`ido-7.1 -O2 -mips2` that had been built with IDO 5.3 (and the reverse, rarer).

The signs (controlled: the same C under both compilers for each; `app/ido_releases.py`):

- 5.3: `lw $at` .. `sw $at` (record copy); `andi $tN,$sM,0xff` .. `move $sM,$tN`; `sll $tN,$sM,16; sra $sM,$tN,16`;
  `sra $tN,$v0,16; move $v0,$tN`; `sll $tN,$aM,k; addiu $aM,$tN,c` (also across a `jal`'s delay slot).
- 7.1: `andi $sN,$sN,0xff` or `sll $sN,$sN,16; sra $sN,$sN,16` with no 5.3 sign.

The measured result: over every function of the IDO N64 games on one machine, by the profile that matched it: the 5.3
signs appear in 867 of 12,313 matched 5.3 functions and in none of 50,725 matched 7.1 or 71 NCC ones; the 7.1 sign in
55 matched 7.1 functions and no matched 5.3 one. About 6,400 open functions of games on a 7.1 default carry a 5.3 sign.
One function's C was 0 under 5.3 and 4,250 under 7.1 while the closest 7.1-tuned text scored 2,300 under both: scores
do not find the release, the target does. A function with C++ idioms and a record copy was 1,755 under 5.3, 30 under
`ido-7.1-ncc` and 0 under `ido-5.3-ncc`.

Failed experiments that would otherwise be repeated: comparing the saved best's score under both releases (the text is
tuned to the wrong one). The absence of a sign says nothing: most 5.3 functions show none.

What is controlled evidence and what is one function: the signs are controlled; the counts are observation over matched
profiles; the NCC back-end case is two sibling functions.
