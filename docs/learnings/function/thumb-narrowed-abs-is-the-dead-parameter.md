---
title: thumb narrowed abs difference is stored back into the dead parameter
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: observation
date: 2026-12-24
---

A 50-instruction squared-distance test (`abs(p->x + p->ox - x)`, the same for y, compared with a summed radius).
Two register rows: `lsls r0, r0, #16; lsrs r2, r0, #16` in the target, `lsls r2, r0, #16; lsrs r2, r2, #16` in the
draft, for the second narrowed difference.

The source change, on the app's judge:

- `u16 d = p->r + r;` as `d = p->r; d += r;` fixed the `adds` operand order: 15 -> 10
  (decomp-repair `call_result_local_product` makes this child).
- The narrowed differences are the `u16` parameters themselves, dead after the subtraction (`y = t;` in place of a
  `u16 dy` local): 10 -> 0. A block-local is tied to the shift's temporary by local-alloc and both take `r2`; the
  parameter is a global pseudo, so the temporary takes `r0`.

Failed, all 10: an inner block for the first abs, `(u16)` staging through `t`, a `u32` shift pair, `do { } while (0)`
around the assignment, declaration order.

decomp-repair's `dead_parameter_narrow_copy` already writes the second step exactly, but its `archs` is `mips` only
(repair request 1798153386-7745).
