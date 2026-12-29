---
title: IDO 5.3 brush model copy with a recomputed submodel byte offset
kind: function
compiler: ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-29
---

A 158-instruction N64 brush model loader calls the section loaders in order,
initializes the hull indices and bounds for each submodel, and creates named
records for later submodels by copying a 0x170-byte model. The raw draft
scored 5094 with MIPS II and 3106 with the same compiler on MIPS I.

Typed 64-byte submodel and 40-byte hull records, the verified float radius
return, and a whole-model assignment scored 1127 under IDO 7.1 MIPS I. The
array-indexed submodel lookup made the compiler add an extra 64-byte induction
cursor in a saved register. Writing the same lookup as a typed base plus the
explicit `submodel_index << 6` byte offset instead produced the observed shift
each iteration. That edit scored 63. The remaining differences were the frame
extent and buffer offset, plus temporary registers in the structure copy.

The target uses `$at` for the repeated word transfers in its three-word copy
loop, an IDO 5.3 signature already observed in other routines. Switching to
IDO 5.3 and using a 12-byte submodel name buffer produced a score of 0 with the
local judge. Twelve bytes hold the `*` prefix, a positive 32-bit decimal index,
and the terminator. The two final changes were tested together. The frame is
0x68 with the name at `sp+0x50` in the exact result.

The app's exact diagnostic and fresh proposal both verified all 158
instructions. The proposal was retained without being applied because the
project's symbol inputs changed during verification. The function remained
open at the end of this observation.
