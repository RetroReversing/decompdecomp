---
title: A constant stored in the delay slot of a branch-likely is an if/else that stores in both arms, computed arm first (KMC GCC 2.7.2)
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

A 382-instruction N64 routine (the function's own profile) that sets eleven float members of a record from a skill number, eight of
them only when a random draw allows it: a constant, or the constant plus a scaled step. Two of the eight store the constant in the
delay slot of a branch-likely (`sltu $v0, $s1, $v0; bnel $v0, $zero, L; swc1 $fs3, 0x494($s0)`) and hold it in a saved float register
hoisted out of the loop. The other six branch with `bnez`, load the constant in either arm and store once behind the join.

The source change, and the measured result before and after (scores, the judge used; `fast_judge.py`, then `compile_and_diff`):

| form of the eight stores | score |
| --- | --- |
| every member through `records[i].m` | 18454 |
| a pointer to the record set at the top of the loop, `p->m = f(0) % 1500 > s ? A : E;` | 2822 |
| `if (f(0) % 1500 > s) p->m = A; else p->m = E;` for the two with the saved register only | 1005 |
| the same for all eight | 5000 |
| `if (f(0) % 1500 <= s) p->m = E; else p->m = A;` for all eight | 0 |

So both shapes in the target come from one source form. Where the constant is in a register, its arm is one store and fills the
delay slot. Where it has to be loaded, the two stores are the same instruction and are merged behind the join, which looks like a
conditional expression. With the conditional the constant is counted too few times to be hoisted.

Failed experiments that would otherwise be repeated: keeping the comparison as `>` with the short arm first (5000: every branch is
turned round).

What is controlled evidence and what is one function: one function, each form scored. The decomp-repair rule
`member_ternary_inverted_if_else_store` recovers it from the conditional (2822 -> 0).
