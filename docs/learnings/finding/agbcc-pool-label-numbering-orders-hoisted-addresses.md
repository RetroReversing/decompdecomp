---
title: agbcc pool label numbering orders hoisted addresses
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: controlled
date: 2026-12-27
---

A GBA function with a loop that reads many globals, where only register rows are left: the addresses hoisted out of
the loop sit in `r8`, `r9` and `r10` in another order than the target's (`mov r9, r0` against `mov r10, r0`), and no
order of statements or declarations moves them.

The rule: agbcc gives a symbol's address a literal pool label, `.LCn`, and a constant address none. Its global common
subexpression pass hashes the label by its name, creates the registers for the hoisted addresses in hash order, and
addresses of equal priority (the same number of uses over the same lifetime) are allocated in that order. So one symbol
address more or fewer earlier in the file renumbers the labels after it, and a step such as `.LC10` to `.LC9` changes
the order of the hash and with it who gets which register.

The source change: one global read through its constant address, `if (*(u8 *)0x030008C0 != 0)`, instead of its extern
symbol, `if (D_030008C0 != 0)`. The isolated judge went from 705 to 0 with that edit alone, and the app confirmed the
match.

Controlled evidence: any one of four different globals of the function read that way, or a symbol passed as an argument
written as its constant, gives 0; reading none of them does not. An inline function earlier in the file that uses the
right number of symbols does the same without touching the function (35, 72, 92 and 129 symbols did), so it is the count
that matters, not which global. One function so far: another may need the reverse, a constant written as a symbol.

What to try: when only the registers of hoisted addresses differ, change one global at a time between its symbol and its
constant address before permuting statements. Both name the same address, so nothing is invented; a constant that is not
an address must never become a symbol for this.
