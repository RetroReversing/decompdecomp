---
title: Parameters passed on to a stub that ignores them, and turned round for a callback
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 15-instruction dispatcher: `if (o->cb == NULL) stub(a, o); else o->cb(o, a);`, `o` the second parameter.

- The stub's matched C is `s32 stub(void)`, so m2c writes `stub()`. The target sets nothing up before its `jal`, which looks
  the same whether arguments are passed on or not. They are: with them `$a0` and `$a1` are in use on that path, `o` stays in
  `$a1`, and the target's `move $v0, $a0` fills the `bnez`'s slot. Without them GCC gives `o` the callback's `$a0`
  and copies both parameters at entry.
- The arguments alone 215 -> 415, dropping the search's copy of `o` alone 235, together 0. Fence depths and return types
  changed nothing.

decomp-repair rule `default_stub_forwards_swapped_callback_parameters` offers both edits as one child.
