---
title: IDO unrolls a reverse byte comparison with early mismatch returns
kind: function
compiler: IDO 7.1 -O3 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-29
---

A 53-instruction N64 byte comparison returned -1 on the first difference and zero on exhaustion. The target
walks both buffers backward. It first compares the residue determined by the low two bits of the length. The bulk
loop then compares four byte pairs, each with its own mismatch exit, before stepping the cursors to the next group.

The draft modeled the residue loop and the four individual checks in C and scored 3590. Historical profile probes
of that draft scored 1245 under IDO 7.1 MIPS I at `-O2` and 1155 at `-O3`. Writing one counted loop with unsigned
byte buffers, decrementing the count before each indexed comparison, gave a byte-identical match under the
`-O3 -mips1` profile shown above. The source had no separate residue path or hand unroll.

The application reverified the exact source and flags together. This case establishes that IDO can generate the
residue path and all four early exits from the compact loop. The simplified source was not measured under
`-O2`, so these results do not establish that `-O3` is the only profile that can unroll this loop.
