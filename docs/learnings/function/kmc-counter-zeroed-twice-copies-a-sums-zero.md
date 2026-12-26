---
title: A loop counter that starts as a copy of a sum's zero was zeroed twice (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

## Symptom

A 61-instruction N64 leaf-like walk: a counted loop over a table of offsets adds two halfword sums and passes their
halves to a callee. The best stood at 670. Near the end three register rows were left (35, 25 or 10, by the order of the
zeros): the target clears both sums and then starts the counter with a copy, `addu $a2, $a3, $zero`, where ours has
`move $a2, $zero`, and the two sums sit in each other's registers.

## Source change and measured result

```c
x = 0; y = 0;                 /* 35 */        k = y = x = 0;               /* 0 */
...                                           ...
for (k = 0; k < h->count; k++) { }            for (k = 0; k < h->count; k++) { }
```

From the saved best, app's judge (`fast_judge.py`, the last confirmed by `compile_and_diff`):

| edit | score |
| --- | --- |
| saved best (guarded do-while, count in a local, word sums, `f = (..) << 2`) | 670 |
| the table pointer `t = p + 4` set beside the record, before the flag | 390 |
| the flag plain 0 or 1, scaled at the index (`+ f * 4`) | 520 |
| both | 150 |
| and the record's address in a pointer local before it is read | 35 |
| and halfword sums with the `for`, the counter zeroed before and in the header | 0 |
| the same `for` with word sums | 244 |

## Why (read from the RTL dumps and cse.c)

With one zero, however it is spelled (`k = y`, any chain, any order), cse replaces the source by `(const_int 0)`: a constant
costs 0 and a register 1. At a second zero the counter is already in the zero's class, so the cheapest source is the
counter itself; cse_insn avoids a set of a register to itself and writes the register that heads the class, here a sum.
flow then drops the first zero, now dead. The copy is one more read of that sum, which raises its priority in global.c and
decides which sum gets which register.

The symptom to look for: `addu $k, $y, $zero` before a loop where `$y` was cleared a few instructions above.

## Failed experiments

- About 200 orders, declaration orders, chains and `k = y` forms with one zero: 10 at best. Word, `u16` and mixed sums: no copy either.
- A one-pass loop or an empty `if` between the zeros to end cse's block: 270, or no change.

## Automation

decomp-repair #6572: `guarded_table_base_before_flag`, `counter_zeroed_with_sums_then_for` and, for a loop that is a `for`
already, `for_counter_zeroed_with_locals_before`. With `const_mul_shift_factor` between the first two, in order: 670 -> 0.
