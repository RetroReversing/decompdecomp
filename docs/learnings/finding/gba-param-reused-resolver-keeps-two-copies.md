---
title: old_agbcc handle resolver whose address parameter becomes the handle keeps two copies after the join
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: observation
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A GBA range check of two objects. The handle is resolved from a global slot, with the slot's address and the handle in
one register, and the result is copied twice after the join:

    ldr r2,=slot ; ldr r0,=anchor ; ldr r2,[r2] ; ldr r0,[r0] ; cmp r2,#0 ; beq L
    ldrh r2,[r2] ; adds r2,r2,r0
    L: adds r0,r2,#0 ; adds r3,r0,#0

The source change, and the measured result before and after (scores, the judge used):

The app's judge, 15 to 0. The resolver is an inline that takes the slot's address as an integer, and that parameter
itself becomes the handle. The result goes through a local set to zero first:

    static inline Obj *resolve(u32 s, u32 *a) {
        u32 b; Obj *r = 0;
        s = *(u32 *)s; b = *a;
        if (s) { s = *(u16 *)s; if (s & 0x10000) s = 0; s = b + s; }
        r = (Obj *)s; return r;
    }
    p = resolve((u32)&slot, &anchor);

What each part does:

- One variable for address and handle: they share a register, and the address does not prefer `r1`.
- The never-true bit-16 test after the halfword read keeps `ldrh` in its own register.
- `r = 0` puts the local's first use before the join. `cse.c` (`make_regs_eqv`) makes a new register the head of its
  class only if it lives past the block or was used before it, and is used later than the old one. That keeps the
  second copy.

The rest was allocation order: do-while(0) fences placed by `fence_solver.py`.

Failed experiments that would otherwise be repeated:

- Fences alone on a ternary form with the right two copies: 80, then 20.
- The same resolver on a sibling function whose target has no copy after the join: 290, against 55 saved. Count the
  copies after the join first.
- On a two-copy target with the resolve already right but one register swapped, the resolver stays at 15; see
  `gba-handle-original-overwritten-before-copy-use.md`.

What is controlled evidence and what is one function:

One exact function. The class-head rule is read from the compiler's source. Taking one part at a time
out of the exact source: a separate local for the handle 405, no zero 925, no bit-16 test 10.
