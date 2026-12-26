---
title: IDO 5.3 compares a halfword through an unsized extern array and swaps the allocated temporaries
kind: function
compiler: ido-5.3 -O2 -mips1
evidence: controlled
date: 2026-12-26
families: [unsized_extern_array]
---

A 34-instruction N64 state update compared a record halfword with a global unsigned halfword before choosing a byte update. The target loads the record field into `$t6` and materializes and loads the global through `$t7`. The saved source declared the global as a scalar extern. It rechecked at 15 under `ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul`. The only differences were three uses of `$t6` and `$t7` in the address materialization and the two `lhu` instructions.

Declare the compared global as `extern u16 table[]` and compare its element zero with the same record halfword. The address, branch and remaining source stayed the same. The existing `unsized_extern_array` family generated the exact candidate in an all-family pass. The isolated judge and the app both measured 0 under the same profile. This case establishes the code generation effect for one compare. The original array extent remains unknown.

The historical score of 615 was from an older evaluation. Use the rechecked 15 for the source comparison.
