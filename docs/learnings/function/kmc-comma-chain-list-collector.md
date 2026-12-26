---
title: A list collector m2c wrote as one comma-chained condition (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 121-instruction walk over a list of objects that collects those near an actor into a global array, up to 30. m2c's draft is a
`for (;;)` whose whole body is one `||` chain with comma assignments. Saved best 1608, now 0; plain typed C was exact in the first grid.

- `swc1 $ft0, 0x10($sp)` and `swc1 $fv1, 0x18($sp)`, each twice: `Vec3 d; d.x = mid; d.z = mid; d.x -= p->x; d.z -= p->z;`, the middle member
  never set. Float temporaries never reach the frame.
- The store cursor is GCC's: `G[n] = obj; n++;`. m2c's `void **p; p += 4` steps 16 bytes, so the draft was a wrong program too. Sign: the array's
  `lui; addiu` comes after the loop's hoisted float constants.
- The counter is `s32` although the function returns `s16` (no `sll; sra` at its step), and the cap returns from inside the loop.
  With an `s16` counter the subscript is worse (1608 -> 2167); with `s32` it is 817.

decomp-repair #6678 (`m2c_comma_store_cursor_counter_index`, `m2c_comma_midpoint_distance_frame_vector`,
`m2c_endless_or_chain_capped_collect_for`): 1608 -> 817 -> 385 -> 0.
