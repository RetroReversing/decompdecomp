---
title: sn281 f64 vector records, compound adds grouped per destination, base built in two stages
kind: function
compiler: sn-n64-281 -O2 -mfp32
evidence: verified
date: 2026-12-24
---

A 489-instruction N64 routine that builds a camera-facing frame from f64 3-vectors and passes four of them by value to
a quad helper. SN GCC 2.8.1, `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32` for this function only: the
single-precision values use even FP registers only, which the range's `-mfp64` does not do.

The source change, and the measured result before and after (the app's judge):

- Eleven `Vec3` locals in frame order, struct assignment for the copies (`p1 = p;`), pool doubles as literals.
- `base.x = delta.x * 32.0; ... base.x += at.x;`: the target stores each member twice. One statement
  `base.x = delta.x * 32.0 + at.x;` scores 3566 on an otherwise exact source.
- The compound adds into the other vectors grouped per destination in member order (`p.x, p.y, p.z, q.x, ...`), with no
  `do { } while (0)` around one of them: 1938 -> 0. Product temporaries may stay or go.
- A scale held in a local (`scale = 32.0 / D; a.x *= scale;`) scores 115; `a.x *= 32.0 / D;` on each member is exact
  (the library's `local_web_split` finds this one).
- Result: 0, from a saved best of 1799.

Failed experiments that would otherwise be repeated:

- `static __inline__` vector helpers taking `Vec3 *` with addresses of locals and globals: the up vector is read through
  a pointer register (3635, or 1290 with global pointer locals). Plain member statements are exact.
- Constants left as extern doubles: 4779; a non-const global cannot stay in a saved register across the calls.

What is controlled evidence and what is one function: all scores are from one function.
