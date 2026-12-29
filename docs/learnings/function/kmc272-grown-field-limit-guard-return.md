---
title: A capacity field grown under a limit is a guard on the field's own sum, then the field stepped (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

A 47-instruction function that grows a record's two arrays (Top Gear Rally 2 `func_8009F0F0`): it adds 0x10 to a `u16`
capacity, returns an error above 65000, allocates `capacity * 5` bytes, copies both old arrays and frees them. The saved
best (10) differed in two register rows: the target has `lhu $a0, 4($s0); addiu $v1, $a0, 0x10`, ours loads and adds in
`$v1`.

m2c keeps the sum in one local that is tested, stored and passed on (`t = p->max; t += 0x10; v = 0x17; if (t <= 0xFDE8)
{ ..; p->max = (u16) t; alloc((t & 0xFFFF) * 5); .. v = 0; } return v;`). The source has no local:

    if (p->max + 0x10 > 65000) { return 0x17; }
    items = p->items; types = p->types;
    p->max += 0x10;
    p->items = alloc(p->max * 5);

| edit of the saved best | score |
|---|---|
| the field tested, stepped and read again | 250 |
| the guard returning first, the local kept | 10 |
| both | 0 |

Why (from the allocation dump of the exact source): the loaded field is a value of its own that the later `+=` also
mentions, so it belongs to global.c, not to one block. `$v0` and `$v1` are taken where it is live, so it gets `$a0`. With
m2c's local, load and sum are one pseudo.

Failed before (32 small-model tries): `u16` and `s32` load locals (205), block-scoped loads, declaration order, typed
prototypes (10). With the guard return, a `u16` or `s32` local for the loaded field or the sum gave 205 or 270.

The library rule `grown_field_limit_guard_return` (decomp-repair #8103) makes both edits as one child: 10 -> 0, and
315 -> 0 on the same draft with the sum in one statement (a controlled variant). One function so far.
