---
title: hull update tested field in shared float local
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g
evidence: observation
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags: a 393-instruction N64 boat hull update
(corner water sampling, impulses, anchor spring), saved best an m2c draft, KMC GCC 2.7.2 with the flags above.
Empty delay slots after calls and nops before `mul.s` gave away `-g`.

The source change, and the measured result before and after (scores, the judge used): a plain typed rewrite scored
800 with `-g` (app judge, standalone). One float local used for every later scalar (count factor, squared distance,
steering sum) and also holding a tested field (`k = p->speed; if (k > 0.0f) ... k ...`) took the last 505 to 0: the
target loads the field into that local's saved register. A count zeroed in the `else` arm that does not set it,
rather than before the `if`, put the prologue saves in order (60 -> 0). A literal `0.0f` passed to a later call
shares the saved register of an earlier zero store.

Failed experiments that would otherwise be repeated: `float_local_merge` and the field and local families named in
repair request 1798118391-9cf6 did not offer the tested-field step.

What is controlled evidence and what is one function: one function.
