---
title: IDO stack homes for a DMA descriptor and completion message
kind: function
compiler: IDO 7.1 -O2 -mips2
evidence: verified
date: 2026-12-26
---

A ROM-to-RAM DMA loop gave a stack descriptor to `osPiStartDma` and a
stack message slot to `osRecvMesg`. The donor-based candidate had the right
frame size, calls and loop. Only the two `addiu` instructions that form the
addresses of the stack objects differed, giving a score of 2.

In order, the local declarations were the I/O descriptor, the completion
message pointer and the chunk length. `ido_spill_home_order` reversed that
sequence. Changing the declarations alone gave the two target stack offsets.
Both the isolated judge and the app verified identical linked bytes and
a score of 0.

The effective profile was IDO 7.1
`-O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`.
The inherited best also scored 2 at `-O3` and 416 with the profile's `-g3`
twin. No compiler change was needed. The all-family proof pass reached the
exact child after judging 117 candidates. This verifies an existing repair
on a frame whose only differences were the address-taken locals' homes.
