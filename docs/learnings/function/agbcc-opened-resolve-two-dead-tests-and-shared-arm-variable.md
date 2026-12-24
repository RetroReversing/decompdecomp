---
title: an opened handle resolve with two dead tests, and switch arms that reuse the mask's outer result variable
kind: function
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-24
---

A 1172-instruction GBA collision step (a switch on a three-bit mask), 570 -> 0.

The target's leading mask is built in a short-lived temporary (`r1`), while the arms' result variable lives in `r6`.
The saved C used one function-level `a` for the mask and for one arm, and gave the other arms their own `s32 a;`. The
exact form is a block-local `s32 t` for the mask (`if (..) mask = t | 1; else mask = t;`, not `?:`, which left 975)
AND no per-arm `a` in three of the arms (cases 3, 5, 6). Each half alone is far worse (22342 and 2605); together 545.

The nullable handle resolve (`cmp r1, #0; beq; ldr base; cmp r1, #0; beq; ldrh r1, [r1]; adds r1, r1, r0`) needed the
helper opened in the body with `ref` reused for every value: a never-true test on the base that writes `ref` before
the inner null test, and a never-true test of the loaded halfword before the add. With only the first: 10 (the
halfword lands in another register). Both are scaffolding and change nothing:

```c
if (((base << 31) >> 31) == 2) ref = 0;
if (ref) {
    ref = (u16 *)(u32)*ref;
    if (((u32)ref >> 31) != 0) ref = 0;
    ref = (u16 *)((u8 *)ref + base);
}
```

Failed experiments that would otherwise be repeated: a fence `do {} while (0)` anywhere between the two tests (the
second cse pass crosses it); ternary, `if`/`else` and `while`/`for`/`switch` spellings of either test with a static
inline helper; `(u32)p > 0`; never-true tests that only write the base or return (the inner test stays folded or the
rows stay); and `fence_solver.py` on the near misses (no plan). See also
agbcc-doubled-handle-test-dead-bit16.md for the `(u16) p & 0x10000` spelling.
