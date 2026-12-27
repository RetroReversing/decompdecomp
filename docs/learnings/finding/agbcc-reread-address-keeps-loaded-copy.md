---
title: agbcc: which copy of a loaded halfword is the original (read the address at each use)
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-27
---

A GBA (Thumb) function loads a halfword from a fixed address, compares it twice and adds 1 to it in the last arm.
The target has `ldrh r0, [r0]` then `adds r1, r0, #0`, compares `r1` and adds to `r0`. With the value held in a `u16`
local (`temp = *(u16 *)0x...;`) agbcc `-mthumb-interwork -O2` wrote the two registers the other way round
(`ldrh r1, [r0]`, `adds r0, r1, #0`): 10, two register rows.

Fix (judge verdict: 10 -> 0): no local; write `*(u16 *)0x...` at each of the three uses. Every read happens before the
first store, so the program is the same. The library family `constant_read_local_inline` makes this child.

Also exact in isolated scoring: an `s32` local with `(u16)temp` in both compares, and an `s32` local set from the load
then copied into a `u16` that only the compares read. Not exact: `(u16)temp` on a `u16` local, a pointer local, a `u16`
copied into a `u16` (10, the same code), `u32` locals (380), an `s32` local alone (580), a volatile read (25).

One function; the mechanism in the compiler was not traced.
