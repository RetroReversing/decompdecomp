---
title: A dropped argument at one call moves a later call's `$a0` set-up (SN GCC 2.8.1)
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-26
---

A 61-instruction N64 object initialiser stood at 10 for 400 attempts. Two register rows differed in the last block:

    target  addiu $a0, $s0, 0x54; lui $v0, 0x21; lh $a2, 0x6C3E($v0); addiu $a1; sw $zero, 0x68($s0); jal; sb $zero, 0x51($s0)
    ours    addiu $a0, $s0, 0x54; lui $a2, 0x21; lh $a2, 0x6C3E($a2); ...

The source change, three facts that only work together (10 -> 0, the app's judge):

1. `*(s16 *)0x216C3E` is `extern s16 D_216C3E;`. An integer address stays inside one load insn, and reload takes the loaded register as its base
   (`lui $a2`). A symbol's `high` is a pseudo of its own and gets `$v0`. Alone 350: the rows order themselves differently.
2. `f();`, the function's first call, is `f(arg0);`. The target only copies `$a0` in the delay slot (`jal f; addu $s0, $a0, $zero`), so the
   argument leaves no instruction. But sched.c `adjust_priority` gives the highest priority to an insn that sets a register set once in the whole
   function (`birthing_insn_p`, `REG_N_SETS == 1`), and hard registers count too. With `f()` the later `addiu $a0` was the only set of `$a0`: it went
   next to its call, below the `lui`. With `f(arg0)` it is set twice and stays above. Alone 10, no row changed.
3. The extern is `const`. `true_dependence` never lets a load pass an earlier byte store (`QImode` is left out of the struct/scalar exception), so with a
   plain extern read in the call's argument, `p->flag = 0;` (an `sb`) is stuck above the `lh`: 420 with 1 and 2. A const load is
   `RTX_UNCHANGING_P` and passes it. (Reading the value into an `s32` local before the byte store also gives 0, with const and the argument.)

How to see it: `passes.py --save DIR`, then the `ready list` lines of `DIR/F.sched`. A priority `7f000001` marks a boosted insn.

Failed: pointer temporaries for the address, `volatile`, an `s16` local for the value (`lhu; sll; sra`), an inline wrapper with an `s16` parameter (same),
the stores after the call or swapped, one `if`/`else` store in place of two. All between 350 and 660.

One function's match is the evidence for the three together; the priorities were read from the compiler's own dump. decomp-repair rule
`literal_address_scalar_read_as_const_extern` makes the whole edit.
