---
title: A global stepped in both arms and stored once behind them is ++G in each arm (KMC GCC -g)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g
evidence: verified
date: 2026-12-25
---

A 26-instruction function: `if (p->mode == 0)` picks one of two sound numbers from a global counter's low bit, and the
counter is stepped in both arms. The target loads and steps the counter in each arm (`lw $v0; addiu $v0, $v0, 1; andi
$v1, $v0, 1; addiu $a3, $v1, K`) and has one `sw $v0` behind the arms.

m2c's form is a local that crosses the join, `if (c) { v = G + 1; t = (v & 1) + A; } else { v = G + 1; t = (v & 1) + B; }
G = v;`. The source was `t = (++G & 1) + A;` and `t = (++G & 1) + B;`; the compiler merges the two stores itself.

| source | without `-g` | with `-g` |
| :-- | --: | --: |
| the local stored behind the arms | 195 | 35 (the sum and its masked copy have each other's registers) |
| `++G` in each arm | 160 | 0 |
| `++G` in the argument of a call written in each arm | 1695 | 955 |

- `-g` is the profile of the nearest matched neighbours. Its sign here is the epilogue, `addiu $sp; jr $ra; nop`, where
  plain `-O2` moves `jr` up and fills its slot.
- An earlier saved best scored 190 because a repair had split the local in two and left the stored one unset on one path
  (since fixed, decomp-repair #6176). A lower score of a wrong program led nowhere.
- From the local's form the library's families stopped at 20. decomp-repair rule
  `arm_global_step_shared_store_preincrement` (#6209) now gives the match in one child.

One function. That a value crossing the join takes another register than one that dies in its arm is a hypothesis: the
allocation dumps were not read.
