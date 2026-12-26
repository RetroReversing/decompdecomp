---
title: An archive entry loader: status set once per leaf, size stepped in place
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

An N64 archive entry loader, 116 instructions: a search loop over 0x14-byte records, then a stored or a packed load, a `u8` status
returned. KMC GCC 2.7.2 `-G0 -mips3 -mgp32 -mfp32 -O2`. The saved best was m2c's shape with `ret = 0;` in front of each nested test, a
packed arm that returned `f(tmp) & 0xFF` itself, and the size in three locals. Rows: `move $s0, $zero` where the target has `move $v0, $zero`
in the branch slots, the call's result in `$a0` instead of `$s0`, and one `move $a1, $zero` where the target has two round a `j`.

**The source change** (app judge, 1520 -> 0):

- `n = f(); if (n > C) { t = n - K; if (M >= t) w = t; else w = E; }` as one size stepped in place, `w = f(); if (w > C) { w -= K; if
  (M >= w) t = w; else t = E; w = t; }` (1275).
- The status set once in every leaf (each default in its own `else`), the packed arm's call result into the same local, one
  `return ret & 0xFF;` (360).
- `v = 0; if (a) { if (b) { v = E; } }` before a call as `if (a && b) { v = E; } else { v = 0; }` (0).

The same function written from the target as `static inline` helpers, the loader returning `u8`, was 470 at the first compile and 0 with the cap
as an `if`/`else` into a local. A matched neighbour that loads by index had the same body: the function is a search plus that helper.

**Failed:** the cap as an inline helper with two returns 505, as `?:` 470. The library's chain from the saved best stopped at 685;
`join_store_into_leaves` alone after the size step 665.

**Repairs:** decomp-repair #6643 (`clamped_call_size_stepped_in_place`, `status_defaults_into_leaves`, a second site of
`default_before_nested_ifs_else_arm`), greedy from the saved best: 1520 -> 1275 -> 360 -> 0. One function so far.
