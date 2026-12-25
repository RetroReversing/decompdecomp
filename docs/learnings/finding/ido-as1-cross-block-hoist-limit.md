---
title: IDO's as1 stops looking for instructions to hoist across blocks after about 11 blocks outside a loop (100 inside one)
kind: finding
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: controlled
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 367-instruction N64 stage object initialiser, not matched: two `(u32) (random() * K)` conversions, then a five-case `switch` with
a `default`. Flags as above. The same C conversion comes out of IDO in two forms:

- hoisted: `lui $at, 0x4F00` above the branch, then `beql $t9, $zero, L; mfc1 $t9, $f10`;
- plain: `beqz $t9, L; lui $at, 0x4F00` (the `lui` in the delay slot).

The target has the hoisted form twice and we get the plain one. The target also leaves the default arm's `lui $a0` in its arm, and
ours moves it into the block that dispatches the switch.

The source change, and the measured result before and after (scores, the judge used):

Measured with a tracing build of the recompiled `as1`. Its cross-block pass takes, for each block, the later blocks it dominates
in order of control depth, and gives up after about 11 tries, or 100 when the block is in a real loop. So a conversion with many blocks after it
in straight-line code is plain, and the same one inside a loop is hoisted. The two limits are the same in the as1 of IDO 4.1, 5.2, 5.3,
6.0 and 7.1.

On the best C (isolated judge 1480, from m2c's 13248), rows that still differ once symbol names are set aside:

| as1 | rows |
| --- | ---: |
| stock | 14 |
| limit raised to 20 or more | 2 (the default arm's `lui $a0`) |
| jump table moved after the function in ugen's assembly, so as1 does not see where the `jr` goes | 5 |
| table moved, limit 11 or more | 0 |

**Solved since:** the installed ido-5.3 does it when the function's own address stands in a table of the same file
([ido-as1-switch-own-address-makes-body-a-loop](ido-as1-switch-own-address-makes-body-a-loop.md)), 1450 -> 0; the limits below are
still right. The changed `as1` runs are experiments, not a profile to use: of 103 matched
ido-5.3 functions, a limit of 20 breaks 3 and 100 breaks 5, and moving the table breaks 9 of the 11 functions that have one.

Steps on the way that are worth repeating (rules in decomp-repair #5708):

- m2c reads the stale `lui $at, 0x4F00` of an unsigned conversion as the next constant. `% 1325400064` was `% 5`, and
  `(s8) (s32) (f * 4.0f)` was `(u32) (f * 4.0f) + 1`: 13248 -> 9368 -> 6078.
- Callees m2c gives an unknown return are `void` together: 1615 -> 1480 for all six, 1615 with any one of three left.
- A pointer local's load and the float store through it on one source line: 1540 -> 1480.
- A double constant passed in `$a2`/`$a3` has to be a literal: only that gives one `lui $at` for both words. The isolated score is lower
  (1440) with the two extern words, though their instructions are wrong, because the literal's relocation has another name.

Failed experiments that would otherwise be repeated:

For the last 14 rows: about 1,600 C forms (constant tests, `do`/`while` shells, `goto`, dead returns, inline helpers); 5.3 and 7.1
passes mixed; the option strings found in as1, ugen, uopt and cfe, one at a time (as1's `-aggr_xbb` changes nothing, `-no_at_compression`
fixes both conversions but moves other rows, 8 left); the C++ form through MIPSpro 7.2.1's `edgcpfe` and IDO 5.3's back end, which makes the
jump table and still leaves the same 14 rows. The Linux-only builds (IDO 5.2, 6.0, cfront, the four-case `cfe`) were not run.

What is controlled evidence and what is one function:

Controlled: the limits, read in as1's code and seen in its trace, and the counts over the 103 matched functions. One function: the table
above and the source steps. The inference first written here, that the
game's own compiler hands as1 the switch in another way, was wrong. Six more open functions of the game have the
hoisted form outside a loop.
