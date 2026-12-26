---
title: An object set-up with a list of random offsets: every pool word a literal, the count a plain conversion
kind: function
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: a 123-instruction N64 set-up function in a module linked
without its KSEG0 bit, so its pool loads read as raw addresses (`*(f32 *)0x215D60`). Saved best 10: one float register, `$f21` for `$f0`,
because one local held both a pool word and the loop's zero.

The source change, and the measured result before and after (scores, the judge used): pool words read from the ROM (at the function's own
ROM delta) and written where they are used, 600.0f, 1.0f, 2.0f, 30.0f, 15.0f and `< 0.0f`, with no float locals; the word 2^31 is the compiler's own, so the
`limit <= x` ladder with `| 0x80000000` is `count = x;` into a `u32`. 10 -> 0 at the first compile (isolated judge, then the app's).

Failed experiments that would otherwise be repeated: splitting only the shared local, the raw reads kept: 40 (the two loop constants trade
`$f21` and `$f22`). Only the raw reads as literals, the locals kept: 1855, and from there `prove_chain.py --families all`
reaches 0 in one step (`arm_private_rename`). So the missing step is the literals: repair list 1798245714-3e5e, whose
listing spelling `(0xADDR >> 16)` the literal families do not read.

Reading the scores: until the whole function is exact, a right literal can cost exactly 300 in the judge though the linked bytes
agree. Here 40 with the 2^31 ladder's raw read became 340 with the plain conversion and the same register rows. Don't drop a
correct literal for that (repair list 1798246709-179b).

What is controlled evidence and what is one function: one function. See also
docs/learnings/finding/raw-pool-literals-unrelocated-overlay.md.
