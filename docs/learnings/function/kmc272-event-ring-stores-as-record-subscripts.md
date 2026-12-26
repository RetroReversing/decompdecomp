---
title: An event ring writer: one record filled by subscripts on the global counter, the counter stepped last (KMC GCC 2.7.2)
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 66-instruction N64 sound-event writer (`gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`, the function's own profile). m2c computes the byte
offset once (`t = n + n * 0x13`), stores each field through its own symbol plus t and steps the counter after the first store. The
target has the scaled index in `$v0` and the stored constant in `$a0`; ours the other way round.

The change: `ring[next].d = -1; ring[next].a = x; ..; if (++next >= 8) { next = 0; }`: a record subscript at every store, the step
after the last. 70 -> 0 (isolated and app judge). A record typed per symbol (one s32 padded to 0x14 bytes) is enough:
decomp-repair `stepped_index_symbol_stores_as_rows`. The clearing loop above it needed no change.

Failed: the stores moved above the step with the offset kept in a local 490; the byte sum written out at each store 2810 and 3260; the
one-pass `do { } while (0)` round the step kept 870. One function.

In the same run a 169-instruction navigation follower went 212 -> 0 by one lost argument: m2c drops a zero fifth argument whose
`sw $zero, 0x10($sp)` stands in the slot of a `beql`, away from the call (320 alone, while a search's `(void) &local;` was still there;
decomp-repair `call_lost_middle_zero_from_sibling`).
