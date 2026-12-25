---
title: A menu handler: compare trees whose arms return, a frame vector of doubles, and stack arguments lost by cross-jumping (SN GCC 2.8.1)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32
evidence: verified
date: 2026-12-25
---

A 335-instruction N64 menu input handler: a `switch` with a jump table on the button, and inside two of its cases a smaller
`switch` on the same value (GCC compare trees of four and three cases). Every arm ends in the same six-argument call. The
function's profile was `-mfp64`; the target keeps doubles in `$f2` beside `$f0`, which is `-mfp32` (20 -> 0 with no C change).

A typed rewrite from the target (the frame vector as three doubles, one record type for the nine tile globals, two nested
switches with `break` arms and one `return 0;` after each) scored 20 at the first compile and 0 under `-mfp32`. The saved
best was at 9796 after 63 attempts. Taken apart, scored with the app's judge run standalone under `-mfp32`:

| Step, cumulative | Score |
| --- | --- |
| saved best | 9806 |
| buffer and unset scalar 16 bytes above it as `f64 sp18[3]` (rule `frame_double_vector_component_test`) | 9481 |
| both trees as switches (rule `return_arm_compare_tree_switch`), shared tail written out, one wrong constant | 9278 |
| lost 5th and 6th arguments per arm, `return 0;`, the globals as one record (repair request) | 730 |
| parameter copy dropped, fences opened, `600.0` literals (library) | 240 |
| the word table declared `extern s32 T[]`, read `T[(s16) x]` (rule `shifted_index_byte_table_extern_typed`) | 0 |

With the arguments in place the two trees alone are worth 5635 -> 730. The rules are decomp-repair #5647.

How to see lost stack arguments: an arm ends `lw $a0, %lo(D)($v0); j L; addiu $v0, $v0, %lo(D)` and the shared tail starts
`L: lbu $v1, 0x5($v0)`, then two `sw` to `0x10($sp)` and `0x14($sp)` before the `jal`. The address in `$v0` is formed only for
that byte, so each arm's call passes a member of its own record.

What failed or was worse alone:

- Appending the arguments as `*((u8 *) &D + 5)` with the globals still declared `s32`: 9278 -> 13885.
- `return 0;` in every arm of the inner switches: 1030; `break;` with one `return 0;` after the switch: 0.
- `((s32 *) T)[x]` on `extern u8 T[]`: 240, unchanged. The extern's own type is what moves the address before the shift.

The scores are this one function's. That the extern's type decides when the table's address is formed was measured here only,
and the reason in the compiler (an address sum against a byte sum) is a hypothesis.
