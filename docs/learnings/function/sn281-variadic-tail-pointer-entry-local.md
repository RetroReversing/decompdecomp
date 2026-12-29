---
title: A variadic wrapper takes its tail pointer into a local at the head of the function
kind: function
compiler: SN GCC 2.8.1 -G0 -mips3 -O2 -mfp64
evidence: verified
date: 2026-12-29
---

A 55-instruction N64 varargs function (`sw $a2, 0x8($sp); sw $a3, 0xC($sp)` at entry) divides two coordinates, calls a
formatter with the variadic tail and passes its result on. The target forms `addiu $a1, $sp, 0x2C` before the loads
and branches. Flags: `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64` (the function's range is set to KMC
GCC, which stays at 250).

Source change: `ap = (s32 *) __builtin_next_arg(arg2);` as the first statement, `ap` passed to the call. From the saved
best (715 under this profile): the local 200, then two globals that were in exchanged roles (the value and the doubling
flag) 165, then the call's extra third argument dropped 0. App's judge. Repairs: decomp-repair rules
`variadic_tail_argument_entry_local` and `doubled_values_guard_global_exchange`, then `callee_arity_trim`.

Tried: `__builtin_next_arg(arg2)` written at the call (the address is formed late) and `&arg2 + 1` kept in the local
(110, arg2 is stored to its home).

This is one function; the mechanism was not read in the compiler.
