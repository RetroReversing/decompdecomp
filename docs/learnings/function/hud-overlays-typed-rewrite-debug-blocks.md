---
title: Flag test and float compare as nested ifs, and a masked table index written shift first (KMC 2.7.2 -g)
kind: function
compiler: gcc-2.7.2-kmc
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags: a 1508-instruction N64 HUD overlay drawer,
a chain of `raceStatusFlags & bit` blocks of draw calls, gcc-2.7.2-kmc `-G0 -mips3 -mgp32 -mfp32 -O2 -g`.

The source change, and the measured result before and after (scores, the judge used): a typed rewrite from the target
scored 19165 without `-g` and 6135 with it (the app's judge through `fast_judge.py`). Then:

- `if ((flags & 2) && (phase < 1.85f))` becomes two nested ifs: 6135 to 2120. With `&&` the two tests are merged into
  a shift and an `and`.
- `place = 1; if (c) place = x;` as `if (c) place = x; else place = 1;` gives the target's `j` over a second copy of
  the next instruction.
- A table of floats indexed `(n << 9) & (7 << 9)` gives `sll 11; andi 0x3800`; `(n & 7) << 9` gives `andi; sll`
  (200 to 0).
- A float local of its own for a later text x position, not the one that holds a slide difference across calls,
  keeps the position in `$f12` instead of `$f20`.

Failed experiments that would otherwise be repeated: none beyond the above; the last source matched (0).

What is controlled evidence and what is one function: all of it is from this one function.
