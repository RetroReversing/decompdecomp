---
title: a wait on two flags with the first address formed apart, a lowest-time record search and a point-in-box test (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

Three small N64 functions, each exact in the app after 3 to 60 local variants. Earlier attempts had tuned the wrong thing.

## Two-flag wait, 11 instructions, 250 -> 0

`lui $v0; addiu $v0, $v0, %lo(A); lbu $v0, 0($v0); bnez` back to the `lui`, then `lui; lbu %lo(B)($v0); bnez` to the same
place. The first load has its address formed apart, the second does not.

    u8 *p = &A;
    loop:
    if (*p != 0 || B != 0) { p = &A; goto loop; }

The address is set in another basic block than the load, so it is not folded into the `lbu`, and the two sets end up as
one (hypothesis: combine works inside one block, and cross-jumping merges the sets; the passes were not dumped).

| Source | Score |
|---|---|
| the C above, or the reset written in both arms | 0 |
| pointer reset in the first arm only | 25 |
| pointer set once, outside the loop | 35 |
| plain reads with two gotos, or `p = &A` just before the read in one block | 260 |
| the same wait as a `while` | 260 |
| nested `do`/`while` with the pointer set inside | 530 |

Reading A through a `volatile` cast (`*(volatile u8 *) &A`) with two gotos is also 0, while an `extern volatile u8 A;` read
by name is 250: the cast, not the qualifier, keeps the address apart. The flags are plain RAM, so the match uses no `volatile`.

## Lowest time in a record table, 39 instructions, 255 -> 0

The matched function next to it walks the same 0x10-byte records, and its loop was exact at once:
`for (i = 0; i < t->n; i++, e++) { if (e->ptr != 0 && e->b2 == 0 && e->time < min) { best = i; min = e->time; } }` with
`u16 i` and `u16 best`. The saved best had read offset 4 for the zero test where the target reads 8: a wrong program,
which no register edit could fix.

| Change | Score |
|---|---|
| both halfwords, cursor at the record's start | 0 |
| `min` set before `best` | 10 |
| `best` a word, masked after the loop | 200 |
| `i` a word | 506 |
| `t->e[i]` in place of the stepped pointer | 1505 |

## Point in a box, 20 instructions, 270 -> 0

Our C had a `move $v0, $a3` before `jr $ra` and every test in `$v0`; the target has the tests in `$v1` and `move $v0, $zero` in
the first branch's slot. All four tests belong in one `if` with `return 1;`, then `return 0;`. The last test is still
the `slt; xori` value. A result variable of any width, `return a && b && c && d;` and nested ifs that set a variable are
all 270.

## What the library does now

- `flag_wait_goto_loop_address_reset` (decomp-repair #6429): the wait, from the saved best and from the plain draft, 0.
- `m2c_member_cursor_masked_counter_tail_step_for` (#6457) also takes the cursor set inside the guard: m2c's draft
  1270 -> 200, then `narrow_masked_local` 0.
- `m2c_zero_result_flag_two_returns` (#6467) also takes an arm that sets the flag to a comparison: 270 -> 0.

The scores are the app's judge (`fast_judge.py`), the zeros confirmed with `compile_and_diff`. Each table is one function.
