---
title: A global record's member addresses are formed in a register in blocks written in the function, and through `$at` in blocks inlined from a helper (KMC GCC 2.7.2)
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: controlled
date: 2026-12-26
---

Neighbouring globals of one record, `extern Cam CAM;`, are reached in two ways in the target: some stores through a formed
address (`lui $s0, %hi(M); addiu $s0, $s0, %lo(M); swc1 $f0, -0xc($s0)`) and others each by name
(`lui $at, %hi(N); swc1 $f0, %lo(N)($at)`), often in the same function. Which one a block gets says how the source was
split:

- a block **written out** in the function forms the address of a member and reaches its neighbours from it, when the
  record is one `extern` (as separate scalar externs it never does);
- the same block copied from a `static inline` helper of the file names every member through `$at`.

Controlled on two neighbours of one N64 camera file, the judge's scores:

| function | block | right form | the other |
|---|---|---|---|
| 447 instructions | the eye's move, twice | `static inline`: 640 (then 0) | written out: 2515 to 6000 |
| 446 instructions | the turn and swing blocks | written out: 0 | every block a helper: 11962 |

So read the target's repeated blocks first: `$at` stores in a block that computes on several members mean a helper; a
formed address that reaches the neighbours by negative offsets means plain code in the function. In m2c's draft the second
shows as `M2C_FIELD(&D_x, f32 *, -0xA4)`, or `&D_x - 0x8C`, which C scales by the element.

**The order of a helper's parameters is the order its arguments are set up.** `offset(f32 *x, f32 *z, f32 a, f32 b)`,
addresses first, is exact; constants first is 640 and the two mixed orders 430. A matched
function of the same file with the same job had the same order: copy a sibling's signature before permuting.
