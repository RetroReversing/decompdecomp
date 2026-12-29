---
title: KMC GCC 2.7.2 sprite drawer, a word argument block, packets through a global cursor and an s8 member compared after its store
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

A 176-instruction N64 sprite drawer, called through a table with a block of argument words. It writes display-list
packets through a global cursor in three stretches (one of them an `if`/`else`), fills a 0x14-byte frame record, and
calls the tile routine with fifteen arguments. Saved at 4250 with m2c's batched stores: `temp = CURSOR;
*(u32 *)(temp + 0x08) = ..; CURSOR = temp + 0x08; ..`.

Written once from the target with typed records and `{ Gfx *g = CURSOR++; g->w0 = A; g->w1 = B; }` for each packet, it
judged 720 at the first compile and 0 at the second (app's judge). The one change between them was the argument block:

- As a record (`args->source`, `args->x`, ..): 720. The cursor's last two stores (`lui $at; sw $v0, %lo(CURSOR)($at)`)
  sink below the `lw $s2, 0($s0)` that reads the block's word 0, down to the next `jal`.
- As words (`s32 *args`, `args[0]`, `args[1]`, .., floats as `*(f32 *) &args[9]`): 0. `args[0]` folds to a plain `*args`,
  which GCC 2.7.2 does not mark as a member of a record, so it may alias the scalar cursor and the stores stay above it.
  The other subscripts keep the mark, so the packets' stores may still pass them.

From the saved best, the four edits and their scores (each alone, then together):

| edit | alone |
| --- | --- |
| the call's result stored to the `s8` member and compared from it (`r.f = f(..); if (r.e == -1 \|\| r.f == -1)`) | 3260 |
| packets as post-incremented cursor blocks | 3615 |
| byte-offset reads `*(s32 *)(p + 0x2C)` as word subscripts | 4100 |
| the local holding -1 written as the literal | 4553 |
| all four | 0 |

The target shows the first one: `sb $v0, 0x49($sp); sll $v0, $v0, 24; sra $v0, $v0, 24` extends the value it has just
stored, which a word local never needs.

The library had the other three (`global_cursor_packets_across_arms`, `global_array_member_read`,
`constant_local_restore`); the first is decomp-repair's rule `stored_call_result_narrow_member_compared` (#8124). In
that order they take the saved best 4250 -> 3260 -> 2615 -> 300 -> 0. With `saved_value_read_back_from_frame_member` in
its place (`r.f = f(..); t = r.f;`) the same chain stops at 1090.

Failed: moving m2c's cursor stores in front of the packet stores without making them packets (5400). A greedy
`prove_chain` over every family stopped at 1700 on its cap of 400 judged variants, on another path.

The mark on `*args` is read from the scores and the order of the stores, not from a compiler dump.
