---
title: A sound library's initialiser: two records passed by address, one loop, three stores in order
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 212-instruction N64 sound-library initialiser, saved best 3114 after seven attempts. Written with the library's records (heap, player,
synthesizer and voice configurations) and one `for`: 280 at the first compile, then two spellings: `G2 = G1 = p->ptr` (the chain stores its
right end first) and the voice record filled `unityPitch, priority, fxBus` (240 with the last two exchanged, 120, 60 and 510 for other orders).

What kept the draft: m2c split both records passed by address into an array and scalars that nothing reads, so their stores were deleted and
the frame came out 0x20 short. An earlier note added a pad for the frame, which moves the records. decomp-repair
`m2c_passed_frame_record_unread_members` (#6735) puts them back, 3114 -> 2956, and typed_record_loops, conditional_store_arms,
neighbour_globals_as_record and independent_statement_swap then reach 0. Without it the greedy chain stood at 801 after 3000 variants.
