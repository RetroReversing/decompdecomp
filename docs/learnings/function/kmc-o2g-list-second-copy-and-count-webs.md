---
title: KMC 2.7.2 -O2 -g keeps a list pointer's second copy and shared loop counts in their own registers
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g
evidence: verified
date: 2026-12-24
---

An N64 racing game's 204-instruction cell tracker (func_8021EE78): three searches over neighbour lists, then a
rebuild of the object's cell links. Saved best 6861 under `-O2`; a typed rewrite under `-O2 -g` closed to 0.

Source changes under `-g`, each with the score of the exact source with only that one undone:

- A second copy of the object pointer (`list = obj;` after the first list call), passed to the list-step call. The
  target shows it as `move $fp, $s5` in a branch's delay slot (671).
- The first two loops share one count local, the third loop and the final `n = obj->unkC; if (n == 0) n = f(obj);
  return n;` another. One local for all three loops swaps `$s2`/`$s3` (70); a separate `result` local costs 875.
- The three global stores in the order radius, x, z (250).

What is controlled evidence and what is one function: one function.
