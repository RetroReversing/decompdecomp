---
title: A j to an address no function has, in a function with an if/else, can mean the segment is mapped at the wrong address
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-29
---

What it looked like: a 58-instruction N64 function at 0x80037D08 whose last difference is one row, `j 0x80099298` where ours is `j func+0x70`. m2c and
earlier attempts read it as a tail call (`return func_80099298();`, 550), but no function is there and GCC 2.7.2 makes no such call.

It is the function's own jump over its else arm: `if (c) { G = 1; } else { G = 0; }` gives the right code everywhere else (150, that row alone).
The target address less the jump's offset in the segment is the segment's real base: 0x80099298 - 0x78 = 0x80099220. The ROM agrees: the next segment
runs at 0x8009E368 and starts 0x5148 bytes later. Calls into the range point at the segment's own functions in the same way.

Branches are relative and hide the mistake, so functions without a `j` match at the wrong address and only those with one can't. Before working on
such a row, check whether `j`/`jal` targets less one constant land on this segment's own code. The fix is the segment's address, not the C.
Not confirmed by a match yet: the project's segment has to be moved first.
