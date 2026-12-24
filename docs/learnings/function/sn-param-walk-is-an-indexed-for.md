---
title: A walk of a parameter that keeps its argument register until the preheader is an indexed for (SN GCC 2.8.1)
kind: function
compiler: SN GCC 2.8.1
evidence: verified
date: 2026-12-24
---

A 57-instruction N64 menu layout routine, `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`. The function
stores its pointer parameter, tests it and its first word, then walks its zero-terminated words, keeping the widest
text width in a global. The target tests `*arg0` through `$a0` and copies the pointer to `$s0` only after the hoisted
addresses, in the loop's preheader.

The source change, and the measured result before and after (the app's judge): the saved best, a guarded do-while over a
`char *` copy of the parameter, scored 1130. `for (i = 0; arg0[i] != 0; i++)` with `arg0[i]` in the body (the loop's own
cursor, made by the compiler) is what gives the late copy. With it `D = MAX(width(arg0[i]) + 0x10, D);` (the width call
written twice by the macro) and the two argument stores in target order were exact. `MAX(D, width + 0x10)` gives `bnel`
for the target's `beql`; the cached `v = D; if (v < w) v = w; D = v;` form is 100 short.

Failed experiments that would otherwise be repeated: a local pointer `p = arg0` inside the guard (1335), and a `while
(*arg0 != 0)` loop stepping the parameter itself (the parameter moves to `$s0` in the prologue, 1330).

What is controlled evidence and what is one function: one function. The rewrite is the decomp-repair rule
`guarded_param_walk_do_while_index_for`, followed by `conditional_ternary` and `allocation_lever`.
