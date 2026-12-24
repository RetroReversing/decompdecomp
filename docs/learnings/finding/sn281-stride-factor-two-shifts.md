---
title: SN GCC 2.8.1 keeps a stride's two-shift factor only when the C spells it
kind: finding
compiler: sn-n64-281 -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A loop stored into 160-byte records by index under sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300
-mhard-float -mfp64. The target computed the offset as `sll v1,i,1; sll v0,i,3; addu; sll v0,v0,4`. A record
subscript (`bones[i].x`), a product (`i * 160`) and two products (`i * 0xA * 0x10`) all compile to one multiply
by 160 (`sll 2; addu; sll 5`).

The source change, and the measured result before and after (scores, the judge used):

`((Bone *) ((u8 *) bones + (i * 8 + (i << 1)) * 16))->x` gives the target's four instructions. In the finished
function, `i * 0xA * 16` scored 1000 and the two-shift factor 0 (the app's judge). In a two-block loop the two
blocks' result registers also depended on the spelling: `i * 8 + i * 2` in both left the second block's address in
another register (40), and `i * 8 + (i << 1)` in both matched.

The same function needed `while (1)` with the `break` test written again at the bottom (a `do {} while` with a top
`break` had the top test copied to the loop's end), and one local for each pair of values the target keeps in one
register across two passes (both counters, a mask and a record start, an index and a record count).

Failed experiments that would otherwise be repeated:

`i * 10 + 4` as a subscript of 16-byte records, a `(i << 3) + (i << 1)` subscript of a 16-byte array and typed
pointer locals all still fold to the multiply by 160.

What is controlled evidence and what is one function:

The folding of `i * 0xA` against the shift forms was checked on a snippet. The register and loop notes are one
function. decomp-repair rule `stride_factor_shift_pair` covers the two spelled-out products.
