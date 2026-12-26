---
title: script interpreter with a 95-entry jump table, one push call per arm and called-pointer updates
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

An N64 script virtual machine's step function (1170 instructions, `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`): a
`switch` on the opcode byte through a jump table, whose arms pop from and push to a halfword stack through small
non-inline accessors of the same file, and end in a few shared tails (`jal push; nop`, then the program counter's step).
The saved best was m2c's draft, 51216: `goto` into shared tails, `unset_v0` after callees whose own match says `void`
or drops its result, `lh`/`lhu`/`lbu` reads written as words, one temporary per value.

The source change, and the measured result before and after (the app's judge):

1. Written once from the target: a record for the script object and one for the stack, callees typed by how the caller
   uses `$v0`, one macro for a two-byte operand, and the push and the step written out in every arm (jump2's
   cross-jumping makes the shared tails), one stack pointer at function level: 6385.
2. That pointer declared in each arm's own block (it was in `$s3` everywhere; the target has it in `$s0`, `$s1`, `$s2` or `$s3`): 4750.
3. Two opcodes numbered by the jump table's holes, `*var(id) = *var(id) + 1` read into a local first (the target loads
   the value before it calls `var` again for the store's address), and the last call's `s16` result held in an `s32`,
   which is what the five arithmetic arms' `sll 16; sra 16` before the shared `jal` hung on: with
4. `*pc + (n - K)` as `*pc - K + n` (GCC folds each into the other's shape): 0.

From the finished source, undoing one edit: the result as `s16` 2540, the called-pointer updates on both sides of `=` 1740,
the constant with `n` 490, all others exact. decomp-repair: `halfword_local_widened_cast_assign` has the first,
`called_lvalue_update_value_first` and `call_sum_constant_joins_first_term` (#7499) the other two.

Failed experiments that would otherwise be repeated:

- With the last arm's result still `s16`, the arms `push(a - pop())`, `a + pop()`, `a * pop()`, `a & pop()` and `a | pop()`
  came out as `j tail; subu` without the extension: the shared tail took the `sll; sra` of the last arm. Staging
  those five results in locals of their own looks like the fix (it was not: they are exact written in place).
  So rows repeated in several arms can come from one other arm that shares their tail.

What is controlled evidence and what is one function:

One function. The single-edit scores above are controlled; that the shared tail is cross-jumping's is read from the
output, not from a `.jump2` dump.
