---
title: IDO 5.3 separates a byte read and increment to recover the index register
kind: finding
compiler: ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-26
---

A 33-instruction N64 state update increments a byte counter, clamps it to 255 and changes
state at the limit. The saved candidate scored 805 under IDO 7.1 with MIPS II flags. It
scored 45 under IDO 5.3 with MIPS I flags. The remaining nine register differences stemmed
from holding the current counter in `$v1` and the current state pointer in `$v0`, the
reverse of the target.

Split `value = byteRead + 4;` into `value = byteRead;` and `value = value + 4;`.
Keep the temporary wide enough to represent values from 256 to 259 before the clamp.
The register roles then agreed with the target, and the isolated judge and app diagnostic
both verified linked score 0 for the same alternate profile. The app saved the exact source and profile.

The existing `call_result_local_product` family produced the two statements directly from
the saved source. The comparison controls the compiler and all other statements for one
function.
