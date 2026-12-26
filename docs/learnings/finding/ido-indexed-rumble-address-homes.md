---
title: IDO 7.1 frame shrinks when indexed array addresses are written at their uses
kind: finding
compiler: ido-7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-26
---

A 108-instruction N64 controller motor worker received a message into a pointer local and formed
four addresses in two static byte tables. Under the original MIPS II profile it scored 805.
Load-delay nops in the target pointed to MIPS I. Under that profile the candidate scored 5:
the frame was 0x60 instead of 0x50, and the addressed message pointer was at 0x5C instead
of 0x48.

Declaring the message pointer later recovered the 0x48 slot and scored 2, with both frame
adjustment instructions still differing. Wrapping that pointer in a one-field record at the
same declaration position also scored 2. Reusing the table pointers or inlining only one table's
addresses could reduce the frame to 0x58, which still differed from the target.

Write all four addresses as `base + (index * stride)` at their uses and declare the message
pointer immediately after the halfword status. The target still keeps indexed addresses in
registers across calls. The frame is now 0x50 and the pointer's slot is 0x48. The app
reverified and accepted score 0 under the MIPS I profile.

The rule `ido_fold_indexed_byte_addresses` followed by `declaration_front` produces that exact
source. The measurements cover one function with the same compiler flags and stable index.
