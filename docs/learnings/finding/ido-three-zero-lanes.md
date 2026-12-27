---
title: IDO materializes three distinct double zeros in a guarded call
kind: finding
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: controlled
date: 2026-12-27
---

A 31-instruction N64 math wrapper compares its double input with zero, supplies zero as a second double argument on the call path, and returns zero on the other path. The target clears both lanes at each of the three uses. Its separate third argument is `1.0`, established by the high word loaded in the branch delay slot and the two following stack stores.

With the four-double callee declaration, correct operands and integer divisor, spelling all three zeros `0.0` scored 670. Spelling only the call argument as integer `0` scored 470. Spelling only the fallback `0.0f` scored 270. Keeping decimal `0.0` in the comparison, passing `0` as the second argument and assigning `0.0f` to the double result on the alternate path scored 0.

Swapping the latter two spellings also scored 0. Each denotes the same double zero after conversion. The matched code separately materializes the guard, argument, and fallback pairs. This extends the earlier observation about [two zero pairs in a clamp](ido-distinct-double-zero-clamp.md).
