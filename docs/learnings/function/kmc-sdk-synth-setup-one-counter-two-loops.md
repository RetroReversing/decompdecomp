---
title: KMC GCC 2.7.2, two counted loops of an SDK set-up function share one counter; the record walk is indexed
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

libultra's n_audio synthesizer set-up (156 instructions): a loop links each voice record of a fresh array, then a second
loop builds a free list. The saved best (45) had only the first loop's registers wrong: the target keeps the counter in
`$s0` and the record pointer in `$s1`, ours the other way round, and it carried an unused `volatile u64 scratch[2]` that an
earlier agent had added to get the target's frame.

The SDK's shape on typed records was 0 at the first compile (another function of the same game with the same 156
instructions had just been matched that way): `for (i = 0; i < n; i++) { pv = &pvoices[i]; ... }`, and the second loop a
`for` on the same `i`.

From the saved best, isolated judge: the shared counter alone 60, the indexed record alone 155, the `for` alone 252, `for`
and index 57, the shared counter with `for` loops and a stepped pointer 60; `for`, index and shared counter 12 with the
scratch array still there and 0 without it. So the index, not a pad, makes the frame: when the frame comes out too small in
a function with an array walk, write `&a[i]` before adding a scratch array.

decomp-repair rule `record_walk_indexed_for_shared_counter` offers the four steps as one child (45 -> 0). The register
order fits the allocator's rule (one counter for both loops has more references than two), which was not checked in the dumps.
