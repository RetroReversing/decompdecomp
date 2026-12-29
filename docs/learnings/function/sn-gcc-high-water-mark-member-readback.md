---
title: A high-water mark written on the stored member read back
kind: function
compiler: SN GCC 2.8.1 -O2 -mips3 (N64)
evidence: verified
date: 2026-12-29
---

A display-list end: the used size is stored in a task member, copied to a global and kept as a high-water mark. SN GCC
2.8.1 `-G0 -mips3 -O2 -mfp64`. The target loads the mark after the cursor's stores, copies the size to a second
register (`move $a1, $a0`) before `slt`, and keeps the cursor in `$a0`.

With the Gfx packets written as `{ Gfx *g = gfx++; ... }`, `p->n = temp; G = temp; if (H < temp) H = temp;` scored 455.
Writing `G = p->n; if (p->n > H) H = p->n;` scored 0 (the app's judge). `if (H < p->n)` with the same reads scored 360:
the comparison's operand order decides where `H` is loaded. Repair: decomp-repair rule `stored_member_high_water_readback`.

Failed: the m2c spelling with a `u8 *` cursor and hand-written word stores stayed at 165 (register rows only) across
many declaration and pointer spellings; the read-back edit alone on it scored 1115.

Evidence: one function, verified.
