---
title: A discarded aggregate return still occupies a matrix stack slot
kind: function
compiler: ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-27
---

An 82-instruction N64 graphics caller builds a double-precision matrix and
transforms a four-double vector. Its first call gets a pointer to one
128-byte frame region in the first ABI argument and a second matrix
pointer in the third ABI argument. The first region is never read afterward.
The second region supplies the matrix for the following transform.

A matrix-returning call written as a standalone statement still receives a
hidden result pointer. IDO reserves the unused 128-byte frame region and
passes its address, while the explicitly passed matrix remains available for
the second call. The second call assigns its four-double result to a vector
local. Read back the result's actual x and z components as two separate
double stores. The input z replacement belongs between the calls, and the
matrix angle uses distinct divisor and multiplier constants before rounding
to float for the call.

The corrected typed source improved the saved 2004-point candidate to
linked-byte equality. The explicit output-pointer spellings and a named
local receiving the otherwise discarded matrix also scored 0. Reversing
the local declaration order scored 13. IDO 5.3 with added `-g3` scored 20;
IDO 7.1 `-O2 -mips1` scored 1025. The initial capped repair pass scored 1905
and still omitted both output stores.

The matching spellings establish the calling convention and the discarded
aggregate's frame slot for this case. The paired `lwc1` and `swc1` rows and
the matched callees supplied the double types and result widths.
