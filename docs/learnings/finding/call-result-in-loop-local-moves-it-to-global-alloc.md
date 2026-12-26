---
title: call result in loop local moves it to global alloc
kind: finding
compiler: SN GCC 2.8.1 -O2 -mips3
evidence: verified
date: 2026-12-26
---

A scale-factor reader (99 instructions, `-G0 -mips3 -O2 -mcpu=VR4300 -mhard-float -mfp64 -mno-split-addresses -fforce-addr`) was
left at 20 with four register rows in one loop, `D[i] = p->scale[i] += (prev = D[i]);`: the target has the address of `D[i]` in
`$a1` and the loaded halfword (`lhu $a2, 0($a1)`) in `$a2`, ours had them the other way round. About 60 spellings of the loop
changed nothing.

local-alloc orders a block's registers by `floor_log2(refs) * refs / length`. The loaded value lives three instructions and its
address eight, so inside the loop the value always goes first and takes the lower register. The target's order needs the value
left out of local-alloc: a variable that flow sees in two basic blocks goes to global-alloc, which runs after it.

The other mention need not leave an instruction. The same local took the result of an earlier call that is only tested,

    if ((prev = func(..)) <= 0) goto fail;

and combine folds that set into the test's own `sll $v0, $v0, 16; blez`. flow has counted the two blocks by then, and the count
is not taken back. 20 -> 0, and the assignment as a statement of its own before the `if` gives 0 too. Putting the call result of
the loop's own arm in the local instead gives 30: there it is compared in full, and that register is the target's `$v1`.

So with two registers exchanged between a short-lived value and something that outlives it, look for a local of the same type
that the function sets elsewhere at no cost: a narrow call result that is only tested is one.

Exact in the app for one function; the pass order is GCC's. decomp-repair's rule
`loop_loaded_halfword_local_holds_earlier_call_result` makes the change.
