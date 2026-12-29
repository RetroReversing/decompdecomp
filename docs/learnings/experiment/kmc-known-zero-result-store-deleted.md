---
title: "A result set to zero again after its own zero test is deleted; a dozen spellings did not keep it"
kind: experiment
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-29
---

**Functions.** Twin N64 bytecode comparisons of 101 and 102 instructions (`gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`),
still open at 310 and 305. Both pop two values (`r = pop(..); if (r != 0) return r;`), then compare them when their
types are equal, else convert both.

**What is missing.** One instruction: the target sets the result register to zero (`move $a0, $zero`) in the equal-types
arm. Ours never does; presumably GCC's cse deletes `r = 0` because `r` is known to be zero after the test (not read in a
dump).

**What helped.** The result's type as a `u8` local, not `s32`: the target loads `0x10` twice, once for that local and once
for a compare, and an `s32` local is reused for the compare. Values as a union of `s32` and `f32`, passed by value.

**What did not keep the zero** (score of each twin): `r = 0` before the test or after it, an enum constant, an inline
function returning 0, the call's result assigned inside the `if` (no change); a separate local for the comparison part
(770 / 960) or for the pops only (820 / 915); `do { } while (0)` around each pop (1025 / 1030) or around the comparison
(760 / 750); a `switch` on the type, and the comparison as an inline helper taking pointers (seen only in a rough local
listing: the helper's outputs go to the stack).
