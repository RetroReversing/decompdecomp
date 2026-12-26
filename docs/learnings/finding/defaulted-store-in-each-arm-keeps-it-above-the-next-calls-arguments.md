---
title: A defaulted value stored in each arm keeps the store above the next call's arguments
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: a 69-instruction N64 timer callback kept at 20
through 4,467 permuter candidates and six agents. Its only rows were two set-ups of the next call exchanged:
`addiu $a3, $sp, 0x18` (an output vector) first and `addiu $s0, $s1, 0x34` (the matrix pointer) just before its `sw`, ours
the other way round. In front of them, `lh $v0; beql $v0, $zero, L; addiu $v0, $zero, 0xC8; L: sw $v0, 4($v1)`, which
the best wrote as `if (!n) { n = 200; } do { t->count = n; } while (0);`. Every spelling of the call's own arguments gave 20.

The source change, and the measured result before and after (scores, the judge used): `if (o->delay == 0) { t->count =
200; } else { t->count = o->delay; }`, and the callee's third parameter `f32` with `-30.0f` where the best passed
`0xC1F00000` to an `s32`. The arms alone 60, the float alone 20, together 0 (the app's judge). The jump pass after
scheduling joins the two stores into the one after the `beql`, but the first scheduler saw them in the arms' blocks, so
neither the store nor anything after it crosses. The fence round a single store does that too, but it starts the next block with
an insn everything depends on, which is what exchanged the two `addiu`s. Without fence or arms the store sinks among the
arguments (120 with this best). decomp-repair rule `zero_replaced_value_store_arms` makes both edits in one child, 20 -> 0.

A rewrite from the target with record types, `&o->mtx` in a local, literal floats and the arms was 0 at once; the literals
read from the ROM are 35.0f and -32.0f, and the best's `*(f32 *) 0x202E70` reads were not needed.

Failed experiments that would otherwise be repeated: with the store after the test (a local, an inline getter, a
ternary) 660 to 1105 for the same rewrite, whatever the spelling of the vector sums and the matrix column.

What is controlled evidence and what is one function: one function, each edit judged alone and in every combination. The
scheduler's part is read from the order of the output, not from a dump.
