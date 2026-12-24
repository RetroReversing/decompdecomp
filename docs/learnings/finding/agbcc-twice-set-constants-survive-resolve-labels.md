---
title: agbcc: constants set twice stay in registers across a handle resolve, and one local for a global's address and value
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

Three functions of one GBA game that resolve a u16 handle (`ldr`, `cmp`, `beq`, `ldrh`, `adds`), all matched in the
app under their own stock profile, `old_agbcc -mthumb-interwork -O2`.

## 1. A constant shared by code on both sides of a resolve (58 instructions, 10 -> 0)

The target sets a mask and two zeros once (`movs`), uses them before and after a second resolve, and resolves in one
register (`ldrh r5, [r5]`, `adds r5, r5, r3`). The two wishes conflict in plain C. `p->flags |= 0x20;` makes a hidden
byte zero, and cse shares it with a later NULL store only while the resolve between them holds no label. The never-true
bit 16 test that keeps the `ldrh` in the pointer's own register adds that label; without the test the load goes through
a scratch register (`ldrh r0, [r5]`), which was the 10.

What matched: name the constants and set the zeros a second time inside the never-true arm, so that no pass can
treat them as constants after the join:

    m = 0x20; y = 0; z = 0;
    { u8 f = s->flags; f |= m; s->flags = f; }
    ...
    if (b) { b = (T *)(u32)*(u16 *)b; if ((u32)b & 0x10000) { y = 1; z = 1; } b = (T *)((u32)b + base); }
    ...
    global = (void *)z;

The value is a u16, so the arm never runs and the program is unchanged. `y` has no other use than a never-true
`if ((u16)y & 0x10000)` near the end, which emits nothing and keeps its `movs` alive; the same test on `z` later was
the last step (5 -> 0).

## 2. The address of a global and its value in one local (119 instructions 10 -> 0, 52 instructions 110 -> 0)

    base = (u32)&gBase; base = *(u32 *)base;

instead of `base = *bank;`. The local crosses the resolve's branch, so local-alloc cannot give the address `r0`. In
the 119-instruction function a never-true `if ((u16)base & 0x10000) base = 0;` after a store that follows the resolve
was needed as well: it keeps `base` live over that store, and reload's round robin then skips its register there
(35 -> 0). See [the round robin](agbcc-reload-round-robin-constant-locals.md).
In the 52-instruction function the returned handle also needed `r = h; h = (u16 *)e;` after the join, then `return r;`.

Failed experiments that would otherwise be repeated:

- Function 1: about 15 grids of labels, gotos, masks and temporaries with the constants left as literals stayed at 10.
  The never-true test with an empty body, a `goto` or a `return` as its arm does not fold away: it leaves
  `movs r0, #0; cmp; bne`.
- Function 1: the test on `y` alone scores 5; a `u8 y` scores 30; `f |= m` written as `m |= s->flags` scores 50.

What is controlled evidence and what is one function:

The scores above are from the local judge that agrees with the app; the exact results are the app's. Part 1 is one
function. Part 2's address local is in two functions; its live-over-a-store test is in one.
