---
title: IDO paired FPU field copies and a halfword variant offset
kind: function
compiler: ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-27
---

A 102-instruction N64 renderer initializer copies two double fields
between aligned records, updates a renderer bit field, and sets a halfword
variant. The saved draft expressed each double copy as one single-precision
load and store. In each case it read the first word and stored it to the
second word of the destination.

Restoring both full double copies scored 40 from 920. The assembly shows
each pair of adjacent loads and stores using the same floating-point
register pair. The overlay layout was checked at the source and
destination before changing the field widths.

With the complete field copies, an in-place OR of the renderer word and
a masked read of that same field scored 5. The final difference was the
order of registers in an addition. Holding the conditional 0-or-10 offset
in a signed or unsigned halfword local scored 0. A word local in either
signedness left the difference, and swapping the operands in the C
expression made no difference.

These are measured controls for one function. An assembly-guarded JSON
rule produced the same 40-point C as the manual field correction. The
guard checks the four consecutive loads and stores to tie both halves
to the original aligned copy. Running it without target assembly or
against the already-correct double fields produced no candidate.
