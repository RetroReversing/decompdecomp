---
title: KMC -g, a sign-split float clamp is exact only on one source line
kind: finding
compiler: gcc-2.7.2-kmc
evidence: observation
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags: a 359-instruction N64 function,
`gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g`, with three `if (y >= 0.0f) { if (y > K) y = K; } else { if (y < -K)
y = -K; }` clamps whose arms share one `bc1tl` tail.

The source change, and the measured result before and after (scores, the judge used): written over several lines, each
positive arm had one `nop` too many between its `c.lt.s` and `j` (370, fast_judge). Each clamp on one line, with or
without the inner braces: 0, confirmed by the app. The machine draft under the old profile scored 8875; the typed
rewrite without `-g` scored 5110.

Failed experiments that would otherwise be repeated: ternaries (470, 820), an `else if` without the outer else braces
(370), the inner `if` on its own line without braces (370). `prove_chain --families all` stopped at 240.

What is controlled evidence and what is one function: one function. decomp-repair rule
`debug_sign_split_clamp_line_join` makes the layout.
