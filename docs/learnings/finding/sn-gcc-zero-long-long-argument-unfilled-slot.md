---
title: Two zero argument moves before a jal with a nop slot are one long long zero
kind: finding
compiler: SN GCC 2.8.1 -O2 -mips3 (N64)
evidence: verified
date: 2026-12-29
---

The target sets `$a0` and `$a1` from `$zero` (`addu $a0, $zero, $zero; addu $a1, $zero, $zero`) and then `jal` with a
`nop` in its delay slot. `f(0, 0)` compiles to the second move inside the slot, as `move $a1, $a0`. SN GCC 2.8.1
`-G0 -mips3 -O2`.

The source was one 64-bit argument, `f(0LL)` with `void f(long long);` (libultra's `osSetTime(0)`): the doubleword move
is one two-instruction insn, which reorg does not put in a delay slot. One function, 165 -> 0 (the app's judge). The
callee's own matched C may be spelled with two word parameters; the calls are the same ABI. Repair: decomp-repair rule
`zero_word_pair_as_long_long_argument`.

Failed: a block-scoped zero local as an argument, two zero locals, a `u32` prototype with `0u` (all 165).

Evidence: one function, verified.
