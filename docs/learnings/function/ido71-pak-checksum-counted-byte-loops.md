---
title: IDO 7.1 Pak checksum wrapper with counted byte loops
kind: function
compiler: ido-7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-26
---

A native Controller Pak save wrapper sums the bytes after a four-byte checksum header in a 0x300-byte image.
Its target has two fourfold-unrolled byte loops, with `lbu` loads, interleaved `addu` accumulation, a four-byte
pointer step and the last addition in the branch delay slot. The wrapper also waits for an outstanding operation,
performs file I/O, checks one recoverable error and clears an invalid image after a read.

The saved source scored 5486. It had missing or duplicated checksum terms and an invented fourth argument to the
clearing helper. Reconstructing those operations from the native instructions, using the genuine API contracts
and expressing each checksum as a natural counted byte loop produced score 0 on the first local compile.
IDO generated the target's unrolled loops without explicit four-byte source expansion. The complete 91-instruction
wrapper was independently judged exact by a coordinator, then saved through an exact compiler trial and ordinary
submission. A readback confirmed matched status, score 0 and the same saved source, header and function profile.

The SDK contracts were checked against the installed SDK headers and native callees: the yield helper takes no
arguments and returns void, the Pak checker takes one object pointer, and file I/O takes six arguments with the
operation flag passed as a byte. The clearing helper's three-argument, void-returning contract was checked against
the native callee and the original Quake implementation. The image's aligned first word holds the checksum;
unsigned-byte access reads its body. Only genuine result, accumulator and index locals were needed.

The first exact candidate used a libc-like declaration for the clearing helper, whose return value is discarded.
Correcting that declaration to the actual void return and signed count preserved score 0 on the second compile.
This checks compatibility of the final contract in this function; it does not establish a causal explanation for
the compiler's allocation or scheduling. A prior note reported a closer manually expanded loop, but its source
was unavailable and its score was not remeasured.

This is one verified native match, not a controlled test of an IDO optimization policy. The maximum byte sum is
764 times 255, so signed and unsigned word accumulators stay in range for this image. No forced registers,
artificial storage, volatile accesses or uninitialized locals were used. Private game source and bytes are omitted.

The reconstruction is not a generic semantics-preserving rewrite of the saved C: restoring missing terms or
removing duplicated terms changes its meaning and requires native evidence. An equivalent unrolled-loop recovery
could be a repair only when every addressed byte, bound, stride, accumulator operation and exit behavior is proven.
No new safe C-only repair rule was established by this result.
