---
title: m2c's extra call argument can be the first one, not the last
kind: finding
compiler: sn-n64-281
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

An N64 UI event handler with a jump-table `switch`, SN GCC 2.8.1 `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300
-mhard-float -mfp64`. The saved source called two matched callees with three arguments where they take two:
`f(self, self->owner, self + 0x18)` for `f(owner, text)`, and `g(self, self->owner, len - 1)` for
`g(owner, len - 1)`. The function's own first parameter was passed first, so every real argument sat one
register too late.

The source change, and the measured result before and after (scores, the judge used):

Drop the leading argument from the call and the prototype. App judge: 375 -> 165 from this edit alone; with a
wrong expression in the same source corrected from the assembly, 0. The `bnel` there had `addiu v0,v1,-1` in
its delay slot and `addiu v0,v1,9` on the fall-through: the two arms are `v - 1` and `v + 9`, not a choice
of `v - 1` or `v` with 9 added after it.

Failed experiments that would otherwise be repeated:

`signatures.py` reports the arity but suggests dropping the last argument; `callee_arity_trim` only drops
trailing ones. Read the target's `$a0`/`$a1` setup to pick the end. Writing the two arms as
`if (v % 10 != 0) m = v - 1; else m = v + 9;` scored 350; `== 0` first (or a ternary) matched.

What is controlled evidence and what is one function:

One function.
