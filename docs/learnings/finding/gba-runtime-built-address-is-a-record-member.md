---
title: A GBA RAM address the target builds at run time is a record member at a base symbol
kind: finding
compiler: agbcc / old_agbcc -mthumb-interwork -O2
evidence: controlled
date: 2026-12-30
---

The target reads `0x0202FE6C` as `ldr r1, =0x0202FD2C; movs r2, #0xA0; lsls r2, r2, #1; adds r1, r1, r2; ldr r1, [r1]`,
while the C folds it into one pool word. agbcc keeps the offset apart only when it is a member (or an element of a
pointer local) over the base symbol.

On one 16-instruction function (agbcc, isolated judge), all with `extern u8 D_0202FD2C[];`:

| source | score |
| --- | --- |
| `*(s32 *)0x0202FE6C` | 760 |
| `((struct S *)0x0202FD2C)->x` (record at the literal base) | 760 |
| `((s32 *)D_0202FD2C)[0x50]`, `*(s32 *)(D_0202FD2C + 0x140)`, `*(s32 *)&D.b[0x140]` | 860 |
| `((struct S *)D_0202FD2C)->x`, `D_0202FD2C.x`, `D_0202FD2C[0].x` | 0 |
| `u8 *base = D_0202FD2C; *(s32 *)(base + 0x140)` (or `s32 *p`, `p[0x50]`) | 0 |

Submitted and matched by the app this way: five functions of 16 to 40 instructions (760, 1335, 780, 770, 770 -> 0).
Rewriting the literals alone lowered about forty more saved drafts of the same game. The rule
`thumb_literal_address_as_shifted_base_member` (decomp-repair) writes the member form where the listing builds the
address, including a second address reached by `subs` from the first.

The same functions hold a lookup, `id == 0 ? NULL : base->objects + (id - 1) * 0x88`. Written twice as a
`static inline` function with `if (id == 0) return NULL;` and `(struct Obj *)((u8 *)g->objs + (id - 1) * 0x88)`,
it took a 56-instruction draft from 915 to 70. `&objs[id - 1]` distributes the multiply (580), and a ternary or a
macro for the lookup is far worse (2000, 2625). The 70 left is one saved register (`push {r4, r5, lr}`), not solved.
