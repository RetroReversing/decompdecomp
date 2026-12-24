---
title: agbcc copy must outlive source or cse2 replaces it
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: observation
date: 2026-12-24
---

A GBA (Thumb) function, old_agbcc -mthumb-interwork -O2: a handle returned by a call is copied into an object
variable and resolved (`o = (Obj *)h; base = *anchor; if (o) o = (Obj *)(*(u16 *)o + base);`), and `h` is resolved
again later in the same block. The target tests and loads through the copy (`cmp r3`, `ldrh r3, [r3]`); the
candidate tested and loaded through the source (`cmp r4`, `ldrh r3, [r4]`).

Source change: a dead read of the copy placed after the last use of the source (`dead_count_0 += (u32)o;` on an
unused local). The copy then outlives the source, so cse keeps the copy as the canonical register; flow deletes the
dead statement afterwards. Judged score 10 -> 0 (byte-identical).

In the RTL dumps the replacement appears between `.cse` and `.flow`, so it is the rerun of cse after loop
optimisation, not the first pass.

Failed experiments: `do {} while (0)` around the copy or the load, `for (;;) break`, `if (0) goto` labels between the
copy and the test, `while (o)` and `switch` wrappers: all left the score at 10.

Controlled evidence: none beyond this one function; the rule about which register cse keeps is read from GCC's
`make_regs_eqv`, not tested separately.
