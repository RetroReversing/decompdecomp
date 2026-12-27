---
title: IDO picks a shared mask register when the first byte store spells out the mask
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: controlled
date: 2026-12-27
families: single_use_inline
---

A 57-instruction N64 state update tests one flag, clears it with a byte store, then sets another flag with a second store to the same address. The target uses one source byte load and one mask. It feeds the first store and the later OR from the same masked value.

The retained source scored 15 under IDO 5.3 MIPS I. It used a signed halfword local for the mask, a volatile byte access to retain the first store, and an ordinary byte access for the second store. In the candidate, the mask and both uses took the preceding temporary register. Existing `single_use_inline` spelled out the pure mask expression at the first store and kept the local for the second store. The compiler still emitted one mask and both stores, now using the target register in all three rows. The result scored 0, and the app independently applied the exact trial. The inherited active score was 100.

Widening the original flag byte local produced scores of 15 or 25. Typed record views without the volatile access removed the first store and scored 165. The volatile record view scored 40. The measurements apply to this one function.
