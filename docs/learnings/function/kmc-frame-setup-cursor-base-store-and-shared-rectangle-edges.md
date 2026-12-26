---
title: Display-list frame set-up: the cursor's base store, a returned last load, and rectangle edges in shared locals (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

Two neighbours (189 and 163 instructions, saved bests 1670 and 2555) that write packets through a global cursor. m2c batches
the stores by schedule; both matched once every packet was its own block, `{ Gfx *_g = gCursor++; _g->words.w0 = A; _g->words.w1 = B; }`.
What was left after that:

- **No store of the cursor's base, only of base + 8, + 16, ...:** `gCursor = buffers[frame];` stands directly before the
  first packet. The packet's own step stores the same address next, so the first store is deleted. With two other
  global stores between them it stays (two extra instructions, 200 -> 0 when moved).
- **`lw $v0, G` near the end that nothing uses:** the function returns `G`, though all seven call sites drop it. As `void`
  700, returning it 0 (decomp-repair `void_returns_last_loaded_global`).
- **m2c gives a callee arguments out of `$a2`/`$a3` and the function none:** `$a0`/`$a1` are never written before the call,
  so they are the function's own parameters passed on.
- **A member tested, then drawn (`lw $a3; beqz $a3; ..; addiu $v0, $a3, -1`), and the next arm's literal `0xF0` in the same
  `$a3`:** the rectangles' two edges are locals reused at every site, `y1 = v->top; if (y1 != 0) ..`, `y0 = ..; y1 = 240;
  if (y0 != y1) ..`, `y0 = ..; y1 = ..;`. With the edges written in place 6115, with the locals 0; the library stops at 965.
