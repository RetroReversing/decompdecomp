---
title: a void draft whose target keeps $v0 free to the end returns the object its two calls passed on (KMC GCC 2.7.2, 10 -> 0)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 35-instruction N64 function: `t = f(..); if (t != 0) { g(t, ..); *out |= flags; }`. m2c writes `void`, since nothing in the listing sets
`$v0`: the first call's result is already there when the guard skips, and the second call's when it doesn't. The only sign is register rows
after the last call: the target takes `lw $a0, 0x18($sp); or $v1, $v1, $a0` where ours takes `$v0`.

Source change: `s32`, `t = g(t, ..)` in the guard and `return t;` at the end. 10 -> 0, judged by the app.

Failed before: other operand orders (20 to 50), a local accumulator (40), reusing the argument (85), three `do { } while (0)` round the `if`
(the saved 10), 150 children of the library's families. decomp-repair rule `void_returns_guarded_call_result` (#6252) makes the edit in one
child when the target branches on `$v0`, calls, and never names `$v0` again before `jr $ra`.

Compare docs/learnings/finding/void-returned-local.md, where a `move $v0, $sN` shows the return.
