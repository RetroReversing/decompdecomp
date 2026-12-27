---
title: An IDO byte selector bitfield can share a word with full-word flag writes
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-27
---

A 53-instruction N64 render-state update first writes a flag word twice.
One mode then loads the byte at the word's address, inserts four bits from
an unsigned halfword index into byte bits 1 through 4, and stores the byte
back. In big-endian order, an unsigned-byte bitfield with widths 3, 4, and
1 puts the selector in that position. A union keeps the full-word and
byte-field accesses on the same storage.

The explicit masking version scored 45. Assigning the selector bitfield
preserved the load and store widths and matched the guarded block's
registers, bringing the score to 20. The remaining four differences were
in the full-word load, ten-bit mask, and halfword store at the function's
end. Inlining that last word read into the halfword store matched at 0.
Staging a halfword result without inlining the read into the store scored
10, and staging the scene pointer with the load scored 70. A scoped local
that narrowed the word to a halfword before the final mask also matched
and still emitted a full-word load.

These scores compare source forms of the same function on one compiler
profile. Full-word writes, the guarded byte write, both coordinate copies,
and the final full-word read remain in the exact target.
