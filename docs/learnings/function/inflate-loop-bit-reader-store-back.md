---
title: inflate loop bit reader store back
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A gzip-style `inflate` loop of 137 instructions (one block header read per pass through a global bit buffer and bit
count, then a call per block type), sn-n64-281 `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`. The saved
best (an m2c draft after hundreds of automatic trials) was at 560, the buffer and the count each split into two locals.

The source change, and the measured result before and after (scores, the judge used):

The app's own judge (`fast_judge.py`, confirmed by submission), 560 -> 0. Writing gzip's shape (one `b` and one `k`,
`NEEDBITS`/`DUMPBITS`, `do { } while (r == 0 && e == 0)`) was 765; a block-local `u32` byte in each refill made it 95;
`do { } while (0)` around the two global stores of `b` and `k` and around the final copy call made it 0.

From the draft, the edits, each removed again from the exact source:

- `buf >>= K; count -= K;` before the two stores, not `G1 = buf >> K; G2 = count - K;` (without: 710)
- an unsigned count, `while (k < 1)`, the flag read once after the loop (without: 400, 85)
- `G-- > 0`, not `(G -= 1, (G > 0))`, which also tests the wrong value (without: 210)
- one result local and an early return (without: 110)
- the one-shot blocks around the stores and the copy call (without: 60, 35), and none around anything else

Failed experiments that would otherwise be repeated:

The library's chain found no child of the saved best under 560 in its first 400. A `static inline` block reader with an
`s32 *e` out parameter keeps `e` on the stack (1367). One shared temporary for both refills scores 670; a `u8` one adds
`andi` (295).

What is controlled evidence and what is one function:

One function. decomp-repair `global_pair_drop_then_flush_fenced` (560 -> 345) and the comma site of
`global_postdec_old_value_test` (560 -> 350, both 135) are its first two steps.
