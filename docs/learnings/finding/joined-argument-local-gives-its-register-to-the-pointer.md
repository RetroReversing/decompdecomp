---
title: A joined argument local gives its argument register to the pointer it is read through
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
families: store_tail_into_arms
---

What the function (or case) looked like and the exact compiler and flags:

A 45-instruction stack-machine handler. Each arm of an `if`/`else` reads a halfword through one record pointer, and m2c
joined the value and wrote the call once: `if (c) { n = **(u16 **)p; } else { n = p[1]; } r = f(a, 0x10, n);`. The only
rows left were four register rows: the target loads the pointer into `$a0` (`lw $a0, 0x14($sp)`, `lhu $a2, 2($a0)`), ours
put it in `$a2` (`lhu $a2, 2($a2)`).

The source change, and the measured result before and after (scores, the judge used):

Write the call at the end of each arm, with the read as its argument: 20 -> 0 (the app's judge). jump2 cross-jumps the
two calls again, so there is still one `jal`.

Why, from global.c: the joined `n` is live across blocks, so it is an allocno, and its copy into `$a2` for the call gives
it a preference for `$a2`. `expand_preferences` then shares preferences between a value set by an instruction and a
value that dies in it when they don't conflict: `p` dies in `lhu n, 2(p)`, so `p` inherits `$a2` and, allocated first,
takes it. With a call in each arm there is no joined allocno to inherit from, and `p` takes `$a0`.

The sign to look for: the base pointer of a load sits in the same argument register as the loaded value, where the
target has it in a lower free one. `explain_regs.py` says "prefers $a2 ... its own copy preference".

`prove_chain.py --families store_tail_into_arms` reaches 0 in one step from the saved best. `call_into_each_arm` and
`conditional_call_branch` make no child of this shape (a result assigned from the call, arms with a guard before the value).

Failed experiments that would otherwise be repeated:

The value through a `u16` local per arm or one shared by both, a union's member, and the first arm reading the spilled
word again instead of `p`: all 20. The value kept in the result local (`r = p[1]; r = f(a, 0x10, r)`): 185. Earlier runs:
the pointer's type and declaration place, 20; a `u16` value, 185; no pointer local, 165.
