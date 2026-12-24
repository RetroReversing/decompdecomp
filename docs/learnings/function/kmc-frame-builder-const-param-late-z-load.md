---
title: KMC GCC 2.7.2 -g frame builder, a const parameter and z components loaded late
kind: function
compiler: gcc-2.7.2-kmc -O2 -g
evidence: observation
date: 2026-12-24
---

A 176-instruction N64 function building a matrix and its inverse from a segment's two end points and the eye position,
`-G0 -mips3 -mgp32 -mfp32 -O2 -g` (the profile of its matched neighbours; the project default lacks `-g`).

On a typed rewrite (end points read into float locals, midpoint, difference, two cross products), app judge:

- `const` on the record pointer parameter alone: 1665 -> 420.
- Statement order (midpoint first, then difference in x, y, z order): 235, only the float register of the last
  component and of the 0.5 constant exchanged.
- The `z` pair taken out of the declarators and assigned just before the midpoint's `z` line: 235 -> 0. Library rule
  `paired_initializers_sink_to_first_use`.

Failed: declarator order of the six loads (no change), a named `half` local, `/ 2.0f`, inline or macro vector helpers
(all worse), line joining.

One function only; no controlled experiment.
