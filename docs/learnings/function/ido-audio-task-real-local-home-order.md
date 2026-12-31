---
title: IDO audio task builder's real local declaration order determines stack homes
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-31
---

Quake's 103-instruction audio frame task builder at `0x8004b318` calls the DMA drain, converts the output buffer
to a physical address, queues the preceding audio buffer, and calls `alAudioFrame`. It checks the command count
using the real `MAXRSPCMDS` diagnostic, then fills and returns the embedded task. The saved candidate scored 1324
under its original profile; the final candidate matched with:

`ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

The function resembles libultra's audio-manager frame handler, but that is an identity lead rather than proof of
its original source declarations. Native field accesses and the audio API support ABI-compatible audio-info,
task and eight-byte command views. The task's command-list pointer and size are set from the existing command
buffer and returned end pointer. Their pointer subtraction is valid under the audio API contract that both refer
to the same command array; the byte size is the command distance times the command width. The ucode boundary
addresses are treated as addresses in unsigned integer arithmetic, avoiding subtraction of unrelated C objects.
The DMA drain is called with no arguments. The diagnostic wrapper forwards the three argument registers to its
callback; the literal and both zero arguments are present in the target.

Correcting the command-list array declaration and byte-address arithmetic reduced the local score from 421 to 6,
but that raw-offset control was not the final source. A task-typed candidate with real, used locals for the task,
previous audio info, physical output address, command count and command end reached 4. Its frame and all
instruction ordering matched; only two stack homes differed. An unchanged guarded IDO stage capture reported
`output_unchanged`, with identical function fingerprints across its four instrumented compiles. Its CFE homes
were: previous info `-8`, physical address `-12`, command count `-16`, and command end `-20`, in a 64-byte frame.
The target used the physical address at `sp+0x38`, command end at `sp+0x34`, and count at `sp+0x30`.

Moving the declarations of those same used locals to the measured home order—physical address, command end,
command count, then previous info—changed the local score from **4 to 0**. No dummy local or padding was added.
The app's fresh trial and suggestion saved the exact match; an independent read-only check confirmed matched score
0, all 103 instruction rows equal, and both saved source hashes equal to
`3f20e8152137847502efaa8f9e43ad80f9ffa50299638d8b47da1aa0c70af423`.

This is a controlled declaration-order change on one function, not evidence that its reconstructed declarations
are original. Keeping the task fields, pointer domains and actual callback arguments correct is necessary before
using this compiler observation on another audio handler. Source and game bytes remain private.
