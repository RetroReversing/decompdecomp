---
title: goto search loop with the member address in a local: one for loop, the address written at each use
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 57-instruction N64 function that finds a free slot in a list inside its first argument. m2c's draft keeps a goto loop
and the list's address in a `register s8 *` local set before it. Every instruction is right and 19 rows differ in the
saved registers (110): the address local shares `$s1` with the fourth parameter in the target, `$s3` in ours.

**The source change:** `for (i = 0; i < count(p + 0x24); i++) { if (get(p + 0x24, i) == 0) { set(p + 0x24, i, q); break; } }`
with the address at each use and no local, 110 -> 0 at the first compile (isolated judge, then the app). loop.c hoists the
address itself, and the loop notes weight its uses so it outranks the first parameter. The sign in the target: the
address is in a saved register inside the loop and worked out again (`addiu $a0, $s2, 0x24`) after it.
`while (i < count(..)) { ..; i += 1; }` and `for (;;)` with a `break` are exact as well.

**Failed:** the same loop with the miss as the first arm (`if (get(..) != 0) { i += 1; continue; } set(..);`), 275; earlier
agents' order of the counter's and the pointer's initialisation, 305.

**Repair:** none needed: decomp-repair's `goto_backward_loop` gives 0 from the saved best in one step (`prove_chain.py
--families all`).
