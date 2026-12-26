---
title: A controller-pak motor thread: the lock's dummy message is an inlined function's local
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

An 88-instruction N64 thread that starts and stops controller-pak motors, saved best 2989. Typed (`while (1)`, a two-byte message
record, 0x68-byte pack records) it was 11 at the first compile, stack rows only: the dummy message of the second receive sits 8 bytes above
the first and the frame is 8 larger. An `s32` in the function or in its block 11, `s32 dummy[2]` 6, `s64` 0, and 0 as the local of a
`static inline` lock function, the likely source: an inlined function's locals start on their own 8-byte boundary.

The library reaches 0 alone from the saved draft: goto_backward_loop 241, linear_subscript_view 11, stack_object_extent 6,
declaration_scope_sink_all 0.
