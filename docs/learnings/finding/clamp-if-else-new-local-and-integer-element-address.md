---
title: a clamped index in $a0 needs the if/else into a new local and an integer element address
kind: finding
compiler: SN64 GCC 2.8.1 -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 510-instruction N64 float routine (a contact impulse on a record of `f64` 3-vectors), `-G0 -mips3 -O2 -mgas -meb
-mcpu=VR4300 -mhard-float -mfp32`. It turns a dot product into a table index clamped to 0..0x3F and takes the
element's address. The target has the index in `$a0`, `bltz; move $a0, $zero` in the delay slot, `beql` for the upper
bound, and `j; sll $a0, $a0, 3` over a second `sll $a0, $a0, 3`.

The source change, and the measured result before and after (scores, the judge used):

- `if (t >= 0) { i = t; if (i >= 0x40) i = 0x3F; } else { i = 0; }` into a local of its own, then
  `p = (f64 *) (i * 8 + (s32) table);`: the clamp rows go to 0 (1050 to 810). `&table[i]`, `i + table` and
  `(s32) table + i * 8` kept the index in `$v1` and lost the `j`.
- The dot product stored in an `f64` local that is later reused for another dot product and for the two scale factors
  handed to a vector-scale macro, and the divisor's product in its own statement
  (`k = d * A; k = speed * 1.73 / (k + B);`), took the float registers to the target's: 75 to 0.
- Vector math as macros on a typed record; `static inline` helpers taking `Vec3d *` made a larger frame and two more
  saved registers (16722 against 2320 with macros).

Failed experiments that would otherwise be repeated:

About 200 spellings of the clamp as `static inline` helpers, min/max helpers, ternaries, gotos and `do {} while (0)`.
An inline helper with `return` statements gives the `j`, but reorg fills the `bltz` slot with the fall-through copy
instead of `move $a0, $zero`. Under KMC GCC 2.7.2 the same source stayed above 18000.

What is controlled evidence and what is one function: one function; the scores are the standalone judge's, and the
app judged the final source 0.
