---
title: An or chain's constant joins the last operand only when written just before it; a two-word record copy clobbers a0-a3
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g
evidence: verified
date: 2026-12-24
---

An N64 mesh display-list builder (1104 instructions). Two vertex colour words and an 8-byte vertex copy.

- The target ORs the last operand with the constant (`or v1, v1, s7`) before joining the rest. Only
  `a | b | c | 0x1F1F1F00 | d` gives that; `a | b | c | d | 0x1F1F1F00` and `a | b | c | (d | 0x1F1F1F00)` are
  folded to `(a | b | c | d) | 0x1F1F1F00`. 100 -> 0 (the app's judge).
- `p->pos = *(Pos *) &q[i];` for a two-word record is a block move that clobbers `$a0`-`$a3`, pushing live values into
  other registers; the target (`lw v1, 4; lw v0, 0; sw v0, 0; sw v1, 4`) is `*(long long *) &p->pos = ...`.
  4430 -> 2276.

decomp-repair rules `or_constant_before_last_operand` and `record_cast_copy_doubleword` do both. One function each.
