---
title: KMC GCC 2.7.2 -O2: a shadow quad drawer whose thirteen packets were written as gfx[0]..gfx[25], published through the parameter
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 217-instruction N64 function, `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2` (its own profile, no change), that fills four
vertices of a double-buffered quad from a position, flushes them and writes thirteen display-list packets through `*arg0`. The
saved best had stayed at 13540. Written once from the target with a vertex and a packet record and a packet macro on a
postincremented cursor, it was **0** at the first compile. Judged with `fast_judge.py`, then recorded as matched by the app.

The target gives each packet its own address (`addu $s2, $fp, $zero; addiu $fp, $fp, 0x8`, thirteen times, `$s0`..`$s7` and `$fp`
saved and constants spilled to the frame). Subscripts off one pointer, `gfx[0]`..`gfx[25]`, use one register and constant offsets.

| edit, from the saved best | score |
|---|---|
| the search's `do { gfx[0] = ..; gfx[1] = ..; gfx[2] = ..; } while (0);` opened, nothing else | 14037 |
| one postincrement block a packet, `*arg0 = gfx + 26;` as `*arg0 = gfx;` | 1125 |
| and the sixth packet's words the right way round (the best had `0x205` first, then `0xB7000000`) | 1045 |
| and the position read as `G->x` at each use, not through a `f32 *d = (f32 *) G;` local set first | 0 |

The last edit undone on the matched source gives 1045 again.

decomp-repair #7162 extends the rule `word_subscript_packet_run_cursor`: runs of any length, the publishing store, a pair in the
wrong word order and the search's scope, in one child (13540 -> 1045); the older `single_use_inline` then gives 0.

One function. That the pointer local's live range decides the 1045 rows was not read in the compiler's dumps.
