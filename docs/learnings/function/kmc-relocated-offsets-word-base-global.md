---
title: Offsets relocated in place: the base global is a word, and the pointer is read back from the field
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: an N64 loader fix-up of 81 instructions (func_80046DF4),
KMC GCC 2.7.2 `-G0 -mips3 -mgp32 -mfp32 -O2`: fields holding offsets become addresses in place, `field = (field & 0xFFFFFF) + base`,
with the base in a global. The saved best (715) typed the base `extern void *G;` and wrote `t = (M & 0xFFFFFF) + G; M = (s32) t;`.

The source change, and the measured result before and after (scores, the judge used), all by the app's judge:

- the callee's two stale arguments (`$a1`, `$a2` still hold the base and the mask at the call) dropped, and the search's
  `do { } while (0)` round that call opened: 715 -> 45. The arguments alone leave 415.
- the base declared as the word it is, `extern s32 G;`, and the pointer read back from the field, `M = (s32) ((M & 0xFFFFFF) + G);
  t = (void *) M;`: 45 -> 0, only together. The rows were `addu $v0, $v1, $v0` for `addu $v0, $v0, $v1`: a pointer sum is
  written base first, a word sum in the order of the C.

decomp-repair rule `masked_offset_base_word_global_read_back` makes the last step; `callee_arity_trim` from the plain form makes the
first (800 -> 45). Start from the plain form: from the saved best the fence kept the chain at 355.

Failed experiments that would otherwise be repeated: the word base without the read-back, 710 (measured with the fence still
there); `sum_shape` on single sums takes 5 points each and never turns them all.

What is controlled evidence and what is one function: every subset of the edits up to three was judged on this function, and the
triple above was the smallest exact one. The matched callee func_80046C84 has the same `extern s32` base: read the callees' C first.
