---
title: A member address held in a local before an earlier branch
kind: function
compiler: KMC GCC 2.7.2 -O2 -g
evidence: verified
date: 2026-12-24
---

A 235-instruction sphere hull test (nested loops over 16-byte records, a float radius then a centre), KMC GCC
2.7.2 `-G0 -mips3 -mgp32 -mfp32 -O2 -g`. The target computes a call's third argument, `addiu $a2, $s1, 4`, right
before the `bnez` of an earlier one-arm `if`, well ahead of the `jal`.

The source change: `radiusA = sa->radius; pa = &sa->center;` set before that `if`, and `pa` passed to the call.
From the same typed rewrite without `pa` the judge gave 975, and 0 with it. With the two statements the other way
round it gave 120 (the radius load and the `addiu` swap). The decomp-repair rule
`member_address_argument_local_before_if` writes the pointer (PR 5282).

Without `-g` the best candidate scored 1360 on the app's judge (13 missing `nop` rows).

This is one function, not a general claim about the scheduler.
