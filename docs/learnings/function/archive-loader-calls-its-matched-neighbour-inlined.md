---
title: An archive loader is its matched neighbour called as a static inline that returns u8, with the guards nested around one returned local (2046 -> 0)
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: controlled
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: a 106-instruction N64 archive loader (the flags above). It looks an
entry up, allocates its size, fills the buffer (a plain copy or a decompression through a work buffer) and frees it again when that failed.
The matched function just before it in the ROM is the fill step. The saved C had that body written out, with early returns.

The source change, and the measured result before and after (scores, `fast_judge.py`, then the app):
- the neighbour's matched C, unchanged, as `static inline s32`, called as `ok = load(table, i, buf);`: 2046 -> 615
- the same returning `u8`: 340. The sign in the target is a second `andi $v0, $v0, 0xFF` after the inlined exits join, although one exit
  already has an `andi` of its own.
- the guards nested, `if (e != NULL) { buf = alloc(e->size); if (buf != 0) { ok = load(..); if (ok == 0) { release(buf); buf = 0; } } } return buf;`:
  0. The sign is `move $v0, $s3` in the slot of every early branch and `move $s3, $zero` after the release.
- with the `s32` helper and the nested guards: 100, which `inline_param_width` takes to 0.

Repairs: decomp-repair rule `allocated_result_guards_nested` (#6667) for the guards (alone on the saved C: 2046 -> 1681). Putting the
neighbour's C in as a call is `app/twin_inlined.py`'s work; whether it does so for this function was not run.

Failed experiments that would otherwise be repeated: setting `buf = 0` after the entry lookup instead of before it costs 115. Every family
from the saved C stops at 1681 at the 400-variant cap.

What is controlled evidence and what is one function: each edit was undone alone. One function.
