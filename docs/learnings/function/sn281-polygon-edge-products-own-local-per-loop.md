---
title: Two products in exchanged registers in one of two equal loops: the later product is a local of that loop
kind: function
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mfp64
evidence: verified
date: 2026-12-26
---

A 190-instruction point in polygon test with two loops of the same body, forwards and backwards. The second loop was
exact; in the first the results of `mul.s $f3, $f12, $f6` and `mul.s $f2, $f14, $f4` had each other's registers. Its C
accumulated the sum (`queryV = v * du; querySum = queryV; querySum += queryU;`) with the `queryV` both loops share.

A product local declared in the loop's own block, and one add with the first product first (`qs = qu + qv;`), is exact
(10 -> 0). The own local alone stays 10 and with the operands the other way round it is 20: a local set in two blocks
is allocated by global.c, a block's own by local-alloc. When one of two equal loops matches, give the other the same
statements and its own locals: copying the statements with the shared locals was 610, all in one round of variants.
decomp-repair rule `accumulated_float_sum_own_product_local`.
