---
title: A call through a two-dimensional function-pointer table is a member of a one-pointer record, T[k][n].fn(..)
kind: finding
compiler: SN GCC 2.7.2 (sn-n64-272-0006) -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-25
---

## Symptom

Four N64 functions of 175 to 222 instructions call a factory through a table with 14 columns. Every instruction is
right, only the order at the call differs: the target forms the table's address first, then `n - 1`, then copies the row index.

```
target                                  ours
lui   $a3, %hi(T)                       addiu $v1, $v1, -1
addiu $a3, $a3, %lo(T)                  move  $a2, $s1
addiu $v1, $v1, -1                      lui   $a3, %hi(T)
sll   $v1, $v1, 2                       addiu $a3, $a3, %lo(T)
move  $a2, $s1                          sll   $v1, $v1, 2
sll   $v0, $a2, 3 ; subu ; sll ; addu $v1, $v1, $v0 ; addu $v1, $v1, $a3 ; lw $v0, 0($v1) ; jalr $v0
```

## Source change and measured result

```c
extern Fn T[][14];                              T[k][n - 1](a, b, k);      /* 2700 */
typedef struct { Fn fn; } Cell; extern Cell T[][14];  T[k][n - 1].fn(a, b, k);   /* 0 */
```

Judged on the 220-instruction set-up function (local judge, then the app: matched, 0). The best earlier spelling,
`n--; (*(&T[0][n] + k * 14))(..)`, was 780; `.fn` with `n--` kept as a statement 540; both together 0. On its
175-instruction updater the plain subscript was 2710 and the member 0. The other two are their twins on another table: 0 at the
first compile after renaming. The row index stays an `s16` local, and the call is written out in both arms (the compiler
joins the tails).

Why (read in GNU GCC 2.7.2's `expr.c`; SN's source is not public, so a hypothesis for this build): an element of an
array of pointers expands as `*(&T + index)`, a sum the compiler may rearrange with the address folded in. A member
of an element goes through `get_inner_reference`, which collects the offset column first, then row, and expands it whole.

decomp-repair rule `fn_table_call_record_cell`.

## Failed experiments

- About 340 forms of a `static inline` helper (parameter order, the table as a parameter, a table pointer local, byte sums):
  510 at best, the same rows each time. The record inside such a helper is 510 too: the call must be written in place.
- The table as a fourth argument. The target's `$a3` only holds the table's address, it is not an argument; with the record
  the extra argument costs 440.

## Evidence

Exact bytes on four functions of one game. The 2710 -> 0 and 780 -> 0 steps change only this spelling (and the
decrement for the second); that other GCC builds behave the same is untested.
