---
title: The audio manager's frame handler is exact from the SDK's source shape (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
families: reread_store_beside_pointed_store, expanded_field_record_view, target_call_arity, symbol_address_local
---

What the function (or case) looked like and the exact compiler and flags:

A 113-instruction N64 function, KMC GCC 2.7.2 `-G0 -mips3 -mgp32 -mfp32 -O2`: libultra's audio manager example, the
handler that sets up one frame's task (`osAiGetLength() >> 2`, `andi 0xFFF0`, `alAudioFrame`, then some twenty `sw`
into the task record). The saved best was m2c's raw offsets, 1395 after 26 attempts.

The source change, and the measured result before and after (scores, the judge used):

Written from the SDK's example with its records (the manager, the audio info, the scheduler task): 1395 -> 0 at the
first compile (fast_judge, then the app). What the records carry: `data_size = (cmdlp - list[cur]) * sizeof(Acmd)`
stands beside the `data_ptr` store (the target reads `list[cur]` twice there), not after the other fields where the
target's `sw` lies, and the scheduler's queue getter takes one argument.

The library also gets there from the saved best: reread_store_beside_pointed_store 1145, expanded_field_record_view
350, target_call_arity 100, symbol_address_local 0. The first run needs more than 400 judged variants.

Failed experiments that would otherwise be repeated:

`Task *t = &info->task;` as an initialiser at the declaration keeps the address in `$s3` across the calls (634);
assign it after the early return.

What is controlled evidence and what is one function:

One function; the chain from the saved best is a second, independent route to the same bytes.
