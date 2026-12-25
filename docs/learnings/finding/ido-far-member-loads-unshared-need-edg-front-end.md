---
title: Several loads past 0x7FFF each through their own `addiu $a0, $s1, 0x7FFF` come from the C++ front end, not from any C spelling (IDO)
kind: finding
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: controlled
date: 2026-12-25
---

The sign: a function that reads members at 0x8000 and past two or more times, each as `addiu $a0, $s1, 0x7FFF; lw $a0, 0x14CD($a0)`, where
ours loads them all from one shared base, `ori $at, $zero, 0x8000; addu $s2, $s1, $at; lw $a0, 0x14CC($s2)`. Seen on `func_802C8FA0`
(90 instructions, aero-fighters-assaul), whose block copy through `$at` says the back end is IDO 5.3.

Why (read from the ucode `cfe` writes, 5.3's):

- a member **load** is `LOD p; LDC 0x94CC; ADD; ILOD 0`: the sum is an expression, and uopt shares its `p + 0x8000` as soon as there are two;
- a member **store** is `LOD p; ..; ISTR 0x94CC`: nothing to share, so `addiu $at, $s1, 0x7FFF; sb` and `lui $at, 1; addu; swc1` are plain C's;
- an array element's store (`m[3][0]`) is a sum again and is shared, in the target too.

The test: in `cfe`'s ucode for the plain C (1755 under 5.3, 1785 under 7.1), the five loads were rewritten as `LOD p; ILOD 0x94CC`, and IDO 5.3's own
`uopt`, `ugen` and `as1` run on it. All 90 instructions were the target's, registers and order included (relocated words apart). So the C was
right and the front end is not `cfe`.

Forty ways to write a member load were compiled with `cfe` (casts, arrays, nested records, unions, bit-fields, volatile, compound
assignment, comma, conditional): none writes an `ILOD` with an offset. A pointer local read at most twice is folded back into the direct load,
but one read more often, or in a loop, gets a register. Don't search C spellings.

What to do: write the plain C, check that only these rows are left, and wait for a profile with the EDG front end and the 5.3 back end (repair
list 1798164270-6e62, which found the same with `edgcpfe` itself). A function with one far load, or with stores only, matches under plain `ido-5.3`.

One function, and its twin by the other request's measurement.
