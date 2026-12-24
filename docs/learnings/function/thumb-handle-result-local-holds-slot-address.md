---
title: a handle result local that first holds the global slot's address, and a doubly fenced store pointer
kind: function
compiler: old_agbcc -mthumb-interwork -O2
evidence: observation
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 138-instruction GBA function whose tail resolves a handle from one global, adds a base from another and stores
`0xFFFF` at `+0xE4`. Saved best 35: every instruction present, the pointer and base in each other's registers
(`r0`/`r1`), then the stored constant and the member address the same way. Its score hid that the two globals'
literal-pool words were also exchanged.

The source change, and the measured result before and after (scores, the judge used):

1. The `u32` result local holds the slot's address first: `e = (u32)&slot; bp = &base_global; e = *(u32 *)e;
   base = *bp;`. The address of the base global is a local-alloc pseudo that takes `r0` and is still live at the
   load, so the result (a global pseudo) conflicts with `r0` and gets `r1`. The registers are then right but the
   `adds r0, r1, #0` before the member offset is missing (4655, one instruction short).
2. The member address is set inside two nested `do { } while (0)` and the store is outside them:
   `H *q; do { do { q = (H *)&((Obj *)e)->mE4; } while (0); } while (0); q->v = 0xFFFF;` with
   `typedef struct { u16 v; } H;`. The loop depth weights the address pseudo above the constant's in local-alloc
   (address `r0`, constant `r1`). Exact: 0 by the app's judge.

Failed experiments that would otherwise be repeated:

- One `do { } while (0)` around the pointer's set, or a fence around the whole member store: unchanged.
- A plain `u16 *q` deref instead of the one-member struct loads the constant in `HImode` (225).
- `bp`/`pp` pointer locals in every declaration order without edit 1: 45 to 55.

What is controlled evidence and what is one function:

Isolated judge scores for each step on this one function. The allocator explanation is read from the `-dl -dg`
dumps and fits the results, but was not confirmed in the compiler's source: treat it as a hypothesis.
