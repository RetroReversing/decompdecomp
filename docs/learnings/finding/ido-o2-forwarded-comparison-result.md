---
title: A comparison wrapper can return its callee’s value without moving it
kind: finding
compiler: IDO 7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: observation
date: 2026-12-26
---

A Quake N64 level initialization routine chooses gravity and prepares its
models. The public QuakeWorld `worldspawn` has the same gravity decision.
[Official QuakeWorld source](https://github.com/id-Software/Quake/blob/master/qw-qc/world.qc)

The target tests MIPS `$v0` immediately after calling a string comparison
wrapper. The wrapper calls the comparison and returns without writing
`$v0` again. A previously matched draft for the wrapper declared it
`void`, which matched its own bytes. The caller's draft inherited that
declaration and tested an uninitialized integer temporary instead.

The existing [`unset_result_tested_after_call` rule](https://github.com/RetroReversing/decomp-repair/blob/main/rules/unset_result_tested_after_call.json)
restores the signed integer prototype, moves the call into the comparison,
and drops the unused temporary. The isolated judge went from 107 to 0 in
one step. The app rejudged the same source and saved it at 0 under the
existing profile.

This case independently confirms the existing rule. A wrapper's
byte-identical body only establishes its instruction stream. The caller's
use of the result and the wrapped function's return instructions establish
the value contract. No compiler flag or evaluation order change was needed.
