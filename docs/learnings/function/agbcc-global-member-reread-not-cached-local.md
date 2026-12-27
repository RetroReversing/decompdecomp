---
title: A global's halfword member read at each use, not cached in a local, moves the added member's register
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-27
---

What the function (or case) looked like and the exact compiler and flags: a 66-instruction GBA fade step (`agbcc
-mthumb-interwork -O2`) on one global record. Only two register rows were left: the target has `ldrh r1, [r3, #4] ; adds r0,
r2, r1`, ours `ldrh r0, [r3, #4] ; adds r0, r2, r0`, in `G.x += s` with `u16 s = G.spd;` read at the top.

The source change, and the measured result before and after (scores, the judge used): no local at all, `if (G.spd != 0)` and
`G.x += G.spd;`, `G.x -= G.spd;` in the arms: 10 -> 0 (the app's judge). The member is still loaded once (`ldrh r2` beside the
`ldrsh` of the test), because the compiler shares the load by itself. In the draft the same local was used again as a
shift count (`s = 8;`), and stays for that as `s32`. decomp-repair rule `thumb_cached_global_halfword_local_reread` (#7737).

Failed experiments that would otherwise be repeated: with the local kept, its type (`s16`, `s32`, `(u16)` casts), the order of
the sum, a staged sum, `static inline` adders by value and by pointer (330 distinct outputs, best two rows), and
`fence_solver.py`. Rereading it in the first arm only: 10 differing rows.

What is controlled evidence and what is one function: one function; the shared load was read in the output.
