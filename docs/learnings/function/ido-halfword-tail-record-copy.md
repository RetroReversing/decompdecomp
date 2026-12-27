---
title: IDO copies a complete record before restoring a halfword
kind: function
compiler: IDO 5.3 -O2 -mips1
evidence: verified
date: 2026-12-27
---

A 32-instruction N64 menu update copies a 22-byte record between two
independent objects. The target reads and preserves the destination's
halfword at byte 18, copies five words with paired `lwl`/`lwr` and
`swl`/`swr`, and copies the last halfword at byte 20. The compiler profile
was `ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul`.

The inherited C omitted the restore and read the wrong final source
halfword. A corrected 20-byte prefix assignment followed by an explicit
halfword copy scored 2655. Assigning the full two-byte-aligned aggregate
between the actual named records, with a local saving and restoring the
destination field, scored 0. IDO scheduled the preserved halfword load
inside the full copy and emitted the final halfword store in the return
delay slot. The app verified linked-byte equality.

Eight full-record spellings reached 0 across array, nested record and union
layouts. Explicit `__unaligned` pointer variants scored 3160. The two
record addresses remain separate C objects even though their linked
addresses are close. The full typed assignment preserves that distinction.
