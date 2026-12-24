---
title: two identical float arms stay unmerged when each stores the member itself (KMC GCC 2.7.2)
kind: finding
compiler: KMC GCC 2.7.2 -O2 -g
evidence: verified
date: 2026-12-24
---

The target held one float steering block twice (`mul.s`, `jal`, `mul.s` by `0.15` and `0.85`, then `j` to a shared
`add.s; swc1`), while ours kept one copy and branched into it (`bnez`, about 40 instructions short). A third arm ends
in `mtc1 $zero; add.s` before the same store.

The source change: each arm stores the member itself, `p->speed = turn * 0.15f + p->speed * 0.85f;` in the two full
arms and `p->speed = p->speed * 0.9f + 0.0f;` in the others, instead of setting two locals `a`, `b` per arm and writing
`p->speed = a + b;` once after the join. With a 416-instruction function judged by the app: 5335 -> 0 (the library's
`join_tail_arm_inline` does this step). Writing `turn = (d - K) * A; turn *= B;` for one product expression then closed
the last register rows (30 -> 0, `compound_operand_split`).

The likely mechanism (not isolated): jump2 first cross-jumps the shared `add.s; swc1` to a new label, and a label it
creates has no jump chain, so the two identical arms that now reach it are never compared with each other.
