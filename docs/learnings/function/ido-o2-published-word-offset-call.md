---
title: IDO keeps a global address when the call reads the published word
kind: function
compiler: IDO 7.1 -O2 -mips2
evidence: verified
date: 2026-12-26
---

A short wrapper loaded a word, published it to a global and called another
function with a constant offset from the published value. Its stored source
had a historical score of 115 and measured 255 when rechecked with IDO 7.1
`-O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`.
The target built the global's full address with `lui` and `addiu`, then
stored through it. The candidate put the low relocation directly on `sw`.

The existing `addressed_global_store_volatile_cast` repair materialized the
address but put it in a different register, scoring 15. A typed pointer
version with a readback and an inline assignment version each scored 25.
Keeping the word local and assigning the global as before, then using
`callee(K, global + N)` in place of `callee(K, local + N)`, scored 0.
IDO forwarded the stored value into the argument and allocated the address
as in the target. The app independently recorded byte identity.

The same text was also exact in isolated probes with IDO 7.1 at `-mips1`
and IDO 5.3 at `-O2 -mips1`. The function kept its current profile. The
`stored_word_offset_argument_readback` rule covers this plain word-local
case when the call has a literal first argument and the assembly shows the
same stored register feeding the offset argument. A sibling wrapper at the
same default profile also measured 255 before the change and 0 in the app
after it. The rule generated the exact saved source for both wrappers.
