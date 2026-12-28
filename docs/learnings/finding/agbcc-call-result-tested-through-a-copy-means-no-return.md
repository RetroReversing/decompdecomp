---
title: A call result tested through a shifted copy, r0 left alone to the epilogue: the C has no return on that path (agbcc)
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-28
fix: "When `bl f; adds r1, r0, #0; lsls r1, r1, #16; cmp r1, #0` branches to the epilogue itself, end the function with the tested block's own `return K;` and nothing after it (rule `thumb_tested_call_result_falls_off_end`)."
---

What the function (or case) looked like and the exact compiler and flags:
A 36-instruction GBA function that looks a record up and passes it on. After the lookup call the target has
`adds r1, r0, #0`, `lsls r1, r1, #16`, `cmp r1, #0` and a `beq` straight to the epilogue; the tested block ends
`movs r0, #1` right before it. The callee returns a u16.

The source change, and the measured result before and after (scores, the judge used):
The draft was `r = f(..); if ((r << 16) != 0) { ..; r = 1; } return r;`: 115 in the app's isolated judge, with the shift
landing in `r0`, and `movs r1, #1; adds r0, r1, #0` at the end. With `return 1;` in the block and no return after it the
isolated judge gives 0, and the app recorded the match. The copy then holds the only use of the result, so it stays in
`r1`, and `r0` still holds the callee's whole word at the exit. How the call and its test are written doesn't matter:
138 combinations of the local's type, the return types and the test compile to the exact code.

Failed experiments that would otherwise be repeated:
Every spelling with a return on that path. A grid of 3,888 (return, callee and local types, the test on the result or a
copy, returning the result, the copy or 0) stops at 130, and 3,072 forms of the draft at 115. A returned local takes the
copy's register, and a returned constant or halfword is loaded or extended.

What is controlled evidence and what is one function:
One function. Its result is only what the callee left when the lookup fails; that its callers ignore it, or that the
callee's word is 0 there, is not confirmed (it has no direct caller). `agbcc-leaf-without-push-is-prologue-bugfix` has the
related case of a leaf that never sets its result.
