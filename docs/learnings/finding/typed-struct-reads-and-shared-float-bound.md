---
title: typed struct reads and shared float bound
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g
evidence: observation
date: 2026-12-24
---

An N64 physics camera update of 498 instructions, built with debug info (empty delay slots, `nop` before `mul.s`).
Judged by the app's own judge.

- Field reads written as casts (`*(f32 *)(p + K)`) alias every global store, so a load cannot move above one.
  The target loaded a field before storing an unrelated global: writing the records as typed structs took the
  score from 3015 to 920.
- The later reload of one field between two global stores came from storing each result straight to its global
  (the store invalidates cse's copy of a load through a pointer, while the scheduler may still move the second load
  above it), not from holding results in temporaries: 920 to 400.
- The clamp bound was one local: `scale = 1.0f; if (b > scale) b = scale;`, every later `scale - x`, and finally
  `scale -= damp;` before a branch, with `scale` passed to the call. Literals score 797 where the local scores 0.
- The last 360 were closed by the library families `const_read_local_pointer`, `packed_body_layout` and
  `reload_temp_inline` (`prove_chain.py --families all --max-judged 2900`; the default cap of 400 stopped first).

Failed: permutations of the statements around the tail and operand swaps plateaued at 335 to 375.

One function; the alias effect of typed struct reads is general scheduler behaviour, the rest is an observation.
