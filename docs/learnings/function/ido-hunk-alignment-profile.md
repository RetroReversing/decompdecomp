---
title: IDO profile on a rounded allocation header
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-31
---

A 38-instruction allocator rounds the requested size and a 16-byte header together,
then calls a cache helper, clears the block, fills its header and returns the next
header-sized address. Its target computes the aligned size with `addiu` and `and`.

The same typed source uses `(size + sizeof(header) + 15) & ~15` and a byte-pointer
base. Under IDO 7.1 `-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
-woff 649,838,712`, an earlier diagnostic scored 65: the aligned value used `a3`
instead of `t6`, cascading through 13 register rows. With the IDO 5.3 profile in
the metadata, the app's compiler trial returned exact, and its ordinary judge
reverified and saved the match. The source text was identical across these two
measurements. The saved machine draft had scored 485 under IDO 7.1 `-O2 -mips2`.

Staging the unrounded sum in a local had also scored 65 under IDO 7.1 MIPS I;
it did not resolve the register cascade. The IDO 7.1 MIPS II typed-source trial
scored 270. The IDO 5.3 exact result is a verified match for one function, not a
controlled proof of which compiler pass causes the difference or a general rule.
