---
title: IDO 5.3 forwards an indexed word store and changes register allocation
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-26
---

A 43-instruction N64 record initializer clears fields, copies an indexed word to
two slots, then calls a helper. Inlining a record-base local moved the frame
setup and took the app judge score from 155 to 35. Seven register rows remained.

The near match used `word = table[input]; *slot = word; other[index] = word;`.
Writing `*slot = table[input]; other[index] = *slot;` scored 0. The destination
pointer still denotes the same ordinary word and no intervening operation can
change it. The emitted code has only the original `lw`. The two `sw` instructions
take the forwarded value from `$t3`, and the first destination moves from
`$t3` to `$a3`.

The compiler's diagnostic listing on the 35-point candidate gave the scalar
local priority 3 and assigned it `$a3`. The readback removes that local. Sixteen
variants changing declaration order or staging the source index or destination
pointer alone scored 35, 45, or 80. A fully typed record view scored 400 because
it duplicated the record-stride multiply.

This is one verified match. The typed 35-point form independently reached 0
with the `indexed_store_copy_readback` rule from
[decomp-repair #7496](https://github.com/RetroReversing/decomp-repair/pull/7496).
