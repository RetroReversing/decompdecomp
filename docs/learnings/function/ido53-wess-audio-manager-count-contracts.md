---
title: IDO 5.3 WESS audio manager: native count and SDK contracts
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-31
---

A 327-instruction audio-manager initializer matched under the exact profile above.
Its public counterpart is `amCreateAudioMgr` in
[pinned DOOM64-RE audio.c](https://github.com/Erick194/DOOM64-RE/blob/205d765a8e1fa129899cc8be9558358f3a8c6c76/doom64/audio.c#L230),
with records in the adjacent `audio.h`. The allocation order, DMA-buffer chain,
two command lists, three output buffers and final synthesizer initialization
establish identity. Independent local judging agreed on score 0, and the ordinary
app save recorded matched status and best score 0. Saved source hashes, header
and function-specific compiler profile were checked.

The native calculation converts the sample-rate/frame-rate quotient to an unsigned
32-bit frame count, rounds upward when necessary, then aligns to 16 samples. The
published reconstruction's signed conversion and the draft's uninitialized temporary
were not valid substitutes. The native unsigned conversion sequence and subsequent
unsigned-to-float comparison provide direct evidence for this role.

Authentic SDK and public records recover the allocation sizes: voice 28 bytes,
audio command 8, linked DMA buffer 20, task 64 with 8-byte alignment, output-info
record 72, I/O message 24 and message queue 24. The manager contains two command
pointers, three output-info pointers and the SDK globals. These are actual fields
and record extents, with no invented padding or unused objects.

The initializer takes a 36-byte synthesizer configuration and a 28-byte caller
configuration. Native consumers confirm that `alInit` receives both globals and
the synthesizer configuration, despite the old draft declaring one argument. The
heap allocator's debug API has five real arguments; its public macro supplies the
filename and line placeholders. The byte-fill helper takes a destination, low-eight-bit
fill value and signed 32-bit count. For normal nonnegative counts its native return
register is zero; the caller discards it. A byte-pointer implementation and public
void-pointer buffer declaration share this machine ABI; assembly alone does not
recover the original pointer-pointee spelling.

The same typed C scored **1035 with IDO 7.1**, then **5 with IDO 5.3**, with otherwise
identical flags. Only commuted operands of one maximum-frame addition remained.
Commuting the written sum alone stayed at 5. Changing only the extra-sample count's
declaration from signed to unsigned 32-bit produced **0**. This isolated measurement
supports an unsigned valid-count view alongside the unsigned frame counts. It does
not prove the original declaration's signedness from a word load or commutative
addition, establish the compiler's internal cause, or justify a generic signedness
repair.

Normal-domain assumptions are explicit: DMA-buffer count is at least one, sample
and frame rates are positive, allocation counts are nonnegative, and byte products
and aligned frame totals are representable by their API types. Observed defaults
were 24 DMA buffers, 32 messages, 2048 bytes per DMA buffer, 80 extra samples and
24 voices. These defaults do not prove every caller valid. The native routine has
no invalid-input guards; a zero DMA-buffer count underflows its unsigned loop bound.
No safety claim for that domain or additional guard is part of the match.
