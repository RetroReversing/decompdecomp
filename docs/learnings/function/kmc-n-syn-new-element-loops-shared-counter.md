---
title: libultra n_alSynNew: two for loops on one counter, the voice pointer indexed (KMC GCC 2.7.2), 45 -> 0
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

libultra's `n_alSynNew` (156 instructions) under `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`. The saved best had `$s0` and `$s1` exchanged in the first loop, whose
pointer steps by 0x8C, and an unused `volatile u64 scratch[2]` to reach the target's 0x40 frame.

The source change, and the measured result before and after (scores, the judge used):

Written from the SDK's body on typed records it judged 0 at the first compile, and in the app (byte-identical), with no unused
array. From the saved best the edits are: the first loop as `for (i = 0; i < n; i++) { p = base + i * 35; ..` for a guarded `do`
with `p += 35`, the second as a `for` over the same `i`, and the array dropped.

| edits | score |
|---|---|
| first loop, array dropped | 57 |
| second loop on the shared counter, array dropped | 72 |
| both loops, two counters, array dropped | 85 |
| both loops, shared counter, array kept | 12 |
| pointer stepped in the first `for`, the rest done | 60 |
| all | 0 |

The target's frame came from the two `for` loops, not from a local: a frame pad in a searched best can stand in for a loop shape.

What would find it next time: decomp-repair rule `cursor_loop_element_for_shared_counter` (#6266).
