---
title: A mask local set in one arm only is the literal at each read (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: a 60-instruction recursive relocator, `x = (x & 0xFFFFFF) +
base` on each pointer of a node, in both arms of an `if`. The target has the constant's `lui` in the `bne` slot and its
`ori $a2, $a2, 0xffff` once at the head of each arm. The saved best held the mask in a local set in the `then` arm only, so the
`else` arm read it uninitialised (GCC warns "might be used uninitialized"): a `nop` in the slot and no `ori` there.

The source change, and the measured result before and after (scores, the judge used): the literal `0xFFFFFF` written at every read
and the local dropped, 210 -> 0 (`fast_judge.py`, then `setup.py try`). Setting the local at the head of the `else` arm too is also 0,
and so is a clean rewrite with one node record.

Failed experiments that would otherwise be repeated: the local set once before the `if` (220: both halves of the constant come before
the branch); early returns and `goto` for the outer branch (210, the same code).

What is controlled evidence and what is one function: one function. decomp-repair `constant_local_restore` describes this edit but
made no child: it took `(p->m0) & mask` for a cast and an address-of. That fix is on the repair list. A compiler warning about an
uninitialised local in a saved best is a wrong program: fix it before reading register rows.
