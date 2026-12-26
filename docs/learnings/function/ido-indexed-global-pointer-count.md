---
title: IDO scalar global index zero reorders loop comparison temporaries
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-26
---

An N64 menu row renderer iterates through a stored array, compares a signed halfword
table entry with the remaining row count, and calls a renderer with different
arguments for the selected and unselected rows. Its active compiler profile was
already IDO 5.3 MIPS I.

Restoring the unselected row's last argument from its target stack store improved
the saved-source score from 180 to 30. The remaining six rows were a cycle of
temporary registers across the table lookup, count subtraction, and branch.
The stock `unsized_extern_array` family scored 0 by declaring the scalar record
pointer as an array and writing all its reads as element zero.

Keeping the scalar declaration and replacing just the count read on the right
of the inner comparison with `(&state)[0]->count` also scored 0. Applying that
spelling only to the selector in the table subscript stayed at 30, as did applying
it only to the pointer read before the loop and the count in the loop bound.
Indexing the count in the inner comparison alongside other reads returned 0.
The source still reads the same pointer object and count field. No compiler
settings, additional locals, or qualifiers were needed.

The app verified linked byte equality for the 59-instruction function. The
same-function controls isolate the useful read. They do not establish an
allocation rule for arbitrary pointer comparisons.
