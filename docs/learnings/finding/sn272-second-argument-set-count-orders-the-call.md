---
title: an unused second parameter passed on decides where a later $a1 = k + 1 is scheduled (SN GCC 2.7.2)
kind: finding
compiler: sn-n64-272-0006 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function looked like: a 91-instruction N64 sprite update. After an early call `g(p)`, an arm calls
`set(p, p->k + 1, &T[p->k])` with a 6-byte element. The target computes `addiu $a1, $v1, 1` before the `sll`/`addu` chain of
the index; ours loaded k into `$a1` and added 1 after the chain. Every other row was right (215).

The source change, and the measured result (fast_judge, then an app trial): the function takes a second parameter it never reads and
passes it to the first call, `void F(Obj *p, s32 arg1) { g(p, arg1);`: 215 -> 0. No instruction is added, because the
value is already in `$a1`.

Why (`passes.py --sched-verbose`): the first scheduler gives an insn that is the only set of its destination register in the
whole function a launch priority (`7f000001` in the dump), and hard argument registers count. With one set of `$a1` in the
function, `$a1 = k + 1` is placed as late as possible; the forwarded argument is a second set, and the bonus goes. So the
order inside one call's arguments can depend on how many **other** calls in the function set the same argument register.

Failed experiments that would otherwise be repeated: about 40 spellings of k + 1 and the index (index +1/-1, a local for
either, narrow types, base-shifted array, an inline wrapper) stayed at 215 or got worse (225 to 810).

What is controlled evidence and what is one function: one function, one edit. What the callee does with the argument is not
known. decomp-repair rule `unused_second_parameter_forwarded`.
