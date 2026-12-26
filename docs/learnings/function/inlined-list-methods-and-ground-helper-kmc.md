---
title: KMC GCC functions whose bodies are inlined neighbours, and a guarded lookup that is a static inline helper
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-26
---

- A five-case task-list command (301 instructions, saved best 4962). The first case holds the bodies of two matched functions
  of the same file (find an entry by id, create one) and the second case holds a third (remove one). Pasted as
  `static inline` copies and called from plain counted `for` loops: 500 on the first compile. The remover using
  `&e->list` directly instead of a local copy lets the loop pass hoist the address: 245. Cases that `break` to one
  `return n;` after the switch, with `default: return 0;`: 0 (decomp-repair `switch_case_returns_one_tail_return`).
- A shadow drawer (147 instructions, saved best 2940). A frame 8 bytes too small, two truncated coordinates copied to saved
  registers before a test, and `move $v0, $v1` in the test's branch slot are an inlined helper with `s16` parameters and
  result: `h = body->height; g = o->ground; if (h - g > K) { r = lookup(x, z, h); } else { r = g; } r += 3; return r;`.
  Every other edit without the helper stops at 1945; the helper with the coordinates as `s16` is 1745, and the
  library's rules reach 0 from there. `r += 3` must be a statement inside the helper: `return r + 3`, or adding 3 at the
  call, is 170. One variable for `g` and `r` is worse too.
- In the same function a packet written by both arms of a test with one cursor step after them is a packet block in each arm
  (825 -> 5, `shared_packet_step_block_per_arm`), and two sums are scaled in place before either is truncated (375 -> 0,
  `scaled_float_pair_in_place_then_truncated`).
