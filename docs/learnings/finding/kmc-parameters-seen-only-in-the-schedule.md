---
title: Two signature facts that only the instruction order shows: passed-on parameters and parameters copied last first
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

Two N64 functions, every instruction right, stuck on order rows only (scores from the project's judge).

**Parameters passed on to the first call.** A 23-instruction wrapper: a call with no visible arguments, then a call with
six. The target loads `$a0` and `$a1` before the stack arguments; ours stored the stack arguments first (140). The function
was drafted `(void)`. With `f(s32 arg0, s32 arg1) { G(arg0, arg1); H(a, b, c, d, e, g); }` it is 0. The two arguments of `G`
cost no instruction, but its uses of `$a0` and `$a1` stand before `H`'s loads of them, and the scheduler orders those two
loads differently. Controlled on the same source: a preceding call with one argument moves only the `$a0` load; an extra
call without arguments, a trailing call, a void return and prototype changes move nothing. Before trying argument
spellings, look at the call before: an argument-free call at the top of a function may be passing its parameters on.

**Parameters copied last first.** A 73-instruction sprite drawer: the target starts `addu $t3, $a2, $zero; addu $t2, $a1,
$zero`, ours the other way round (10). Parameters used directly are copied in their own order, whatever the body does
(about twenty body, type and local variants all stayed at 10). `T2 **arg2 = c; T1 *arg1 = b; T0 *arg0 = a;` at the top is 0. All
three copies are needed: without the first parameter's, or first to last, it is 470 to 515.

decomp-repair rules `incoming_parameters_passed_to_first_call` and `parameters_copied_to_locals_last_first`, both guarded
on the target's listing. One function each.
