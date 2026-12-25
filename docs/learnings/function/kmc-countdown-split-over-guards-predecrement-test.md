---
title: A halfword countdown decremented in both guards' delay slots is one `while (--n)` (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-25
families: m2c_split_arm_decrement_predec_test
---

What the function (or case) looked like and the exact compiler and flags:

An 18-instruction N64 leaf that scans a record's pointer slots with a loop counted down in a `u16`, returning 1 at the
first entry with a flag clear. The target has `addiu $v0, $v1, -1` in the delay slots of both guards (`beql`, then
`bnez`), then `move $v1, $v0; andi $v0, $v0, 0xffff; bnez $v0`. m2c drafts that as `v = n - 1;` in each arm, `n = v;` at
the join and a test of `v & 0xFFFF`.

The source change, and the measured result before and after (scores, the judge used):

The decrement is one expression, in the loop's test: `do { ..; p += K; } while (--n);`. m2c's draft 520 -> 0 (the app's
judge). In the draft's own goto form, dropping both `v = n - 1;` and the copy and testing `if (!(--n))` is also 0: that
is decomp-repair's `m2c_split_arm_decrement_predec_test` (#6207).

Failed experiments that would otherwise be repeated:

- `n--; } while (n != 0);`: 315. The new count goes straight to the counter's register, without the `move`.
- `for (n = *p; n != 0; n--)`: 425, with an entry test the target lacks.
- A saved best of 225 was a wrong program: an old repair had split `v` in two, so one path read an unset value.

What is controlled evidence and what is one function:

One function, but the test's spelling was varied alone: `--n` and `--n != 0` give 0, `n--; n != 0` gives 315. That the
expression's value and the variable being separate pseudos makes the copy is a hypothesis; the dumps were not read.
