---
title: libultra's amCreateAudioMgr is exact from the SDK shape; from m2c's draft the last step is alInit's lost second argument
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: a 265-instruction N64 function just before
`__amMain`, the SDK's audio manager creation, under the game's own profile. It stores the scheduler and the DMA length,
picks 0x50 or 0xF0 extra samples by the output rate (`sltiu 0x5622`), sets the frequency, allocates the DMA buffers,
messages, command lists and three 0x90-byte audio records from the heap, computes the frame size from a `u32` to `f32`
conversion (`bgezl` with an `ldc1` bias), then makes three queues and the audio thread.

The source change, and the measured result before and after (scores, the judge used): isolated judge, then the app.
Written from the SDK's shape with typed records (the manager record at its own symbol, `DMA buffers` as an array of
0x14-byte records, `for` loops over the members, `(f32) amc->framesPerField * c->outputRate / (f32) fps`): m2c's 4830 ->
2045 at the first compile, -> 0 with two corrections: the extra samples stored in each arm of an `if`/`else` (a `?:` of
0x50 and 0xF0 compiles to `negu; andi; ori` with no branch), and one member of the audio record two bytes further on.

From m2c's draft the greedy chain (`typed_record_loops`, `override_store_split`, `expanded_field_record_view`,
`assignment_use_sink`, ..) goes to 295 with no hand edit and stalls on one thing: `alInit(&g)` where the target also sets
`$a1` from the saved copy of the second parameter (`addu $a1, $s3, $zero` in the slot). With `alInit(&g, arg1)` that
source is 0 once the chain's copy of the third parameter is dropped again. m2c left the argument out because the
project's matched `alInit` takes one parameter. That C is exact, since `alInit` passes `$a1` on to `alSynNew`
untouched, but the SDK's has two: a matched callee's parameter count is a lower bound when it calls something itself.

Failed experiments that would otherwise be repeated: the argument added to m2c's draft alone is worth 350 of 4830, so it
looks minor there; it is the last 295 once the records and loops are right.

What is controlled evidence and what is one function: the exact bytes are the judge's. decomp-repair rule:
`call_second_argument_saved_parameter`.
