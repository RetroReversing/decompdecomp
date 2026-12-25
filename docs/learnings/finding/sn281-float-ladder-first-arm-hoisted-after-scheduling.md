---
title: li after the value's lw in a float choice means an else-if ladder hoisted by jump2, not a default (SN 2.8.1)
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32
evidence: controlled
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A double picked by a state of 1, 2 or anything else. The target:
`lw $v1, 0x48($v1); li $v0, 1; ldc1 $f26, K0; beq $v1, $v0; li $v0, 2; ldc1 $f26, K1; bne $v1, $v0; ldc1 $f26, K2`.
m2c drafts it as overwritten defaults, `v = K0; if (t != 1) { v = K1; if (t == 2) { v = K2; } }`, which gives the same
instructions with `li $v0, 1` before the `lw` (two rows, 60).

The rule: which pass decides it, and which input it keys on:

jump.c turns `if (c) { x = a; goto l; } x = b;` into `x = a; if (c) goto l; x = b;`, but only when `x = b;` is the next
insn after the jump. For the outer test of a ladder that is false in the first jump pass, because the inner test's
`li 2` comes first. The second scheduler then moves the inner constant's load above that `li`, and the jump pass after
reload does make the change, by now too late for the scheduler. So the first constant takes no part in scheduling the
compare. A default assignment, or an `if`/`else` the first jump pass can already convert, is scheduled with it.

The tested value has to be a local. A member read again in each test is dead after the first one, and jump threading then
joins the test with an earlier test of the same member (880, and the record's address kept in another register).

Failed experiments that would otherwise be repeated:

On the same function: the default nest with or without a local, a `goto` form, `1 != t`: 60. A ladder on the member itself:
880. A `switch` with `default` before `case 2`: 200 (right order, the last two constants exchanged). Nested ternaries on a
local: 1200. An inline function returning from each arm of the ladder on its parameter: 0, the same as the local.

What is controlled evidence and what is one function:

Seen in the compiler's own dumps (`jump`, `sched2`, `jump2`) for the forms above, on one function. decomp-repair rule
`float_default_nest_equality_ladder` makes the change from m2c's spelling (60 -> 0).
