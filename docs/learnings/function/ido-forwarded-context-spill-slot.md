---
title: IDO forwards the incoming context to place its spill in the call delay slot
kind: function
compiler: ido-7.1 -O2 -mips1
evidence: controlled
date: 2026-12-26
families: [call_forwarded_arguments]
---

A 20-instruction N64 state initializer stored a pointer at offset zero, called an initializer, and wrote a numeric helper's widened result into the same state. The target passes the state in the incoming `$a0` and stores `$a0` to its argument home in the first `jal` delay slot. The later `cvt.d.s` result is stored as two `swc1` instructions.

The saved source declared and called the first initializer with no arguments. Its matched definition takes `void **` and reads the field just stored by this caller. Passing the incoming state uses the existing argument register, so there is no separate setup instruction for that value. Its stack home stays available for the later loads across both calls.

| Profile and source | Linked score |
|---|---:|
| Inherited IDO 7.1 MIPS II profile and saved source | 560 |
| IDO 7.1 MIPS I profile and saved source | 50 |
| Same MIPS I profile with context forwarded and the callee prototype corrected | 0 |

The MIPS I flags were `-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`. The existing `call_forwarded_arguments` family found an exact child under that profile. An independent app compiler trial also confirmed the exact C with the callee's matched `void **` prototype and applied it for this function.

A prior measured attempt read the inner halfword through the second incoming argument instead of rereading the stored pointer after the call. It worsened the score to 400 under the earlier MIPS I trial. Keep the post-call read when only the missing forwarded context needs repair.
