---
title: vector copy reloads through inline helper
kind: finding
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:
A function updates two global vectors of three doubles (component writes or `+=`) and then copies each into three
scalar globals with the middle one negated. The target reads all three components back from memory by symbol after
the stores. The same statements written in place make cse forward the just-stored values (no `ldc1` by symbol, other
registers, a shorter function). Target uses even float registers only, so the profile is `-mfp32`.

The source change, and the measured result before and after (scores, the judge used):
The three copies moved into `static inline void copy(f64 *x, f64 *y, f64 *z, Vec3d *v) { *x = v->x; *y = -v->y;
*z = v->z; }` (a `f64 *v` with `v[0..2]` works too): app judge 4280 -> 0 (all four copy sites together; each alone
3140 to 3625). The struct members also have to be read as members, not as separate scalar externs: they are one
object, so reads stay behind the stores.

Failed experiments that would otherwise be repeated:
None of these reloaded: a block with local pointers, `do { } while (0)` around the writes, reading through
`(Vec3d *)&scalar`, a shared pointer variable for the writes, `-fvolatile`, `-fno-force-mem`, `-fforce-addr`.
`volatile` on the vectors changes the order of the stores.

What is controlled evidence and what is one function:
The helper is measured on one function. decomp-repair rule `vec3_negated_copy_inline_helper` writes it.
