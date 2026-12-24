---
title: old_agbcc keeps a fresh handle in r0 when its block-local rivals are made global
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-24
---

A 216-instruction name-entry screen (`bl` spawn, then a handle resolve `ldr r1, =anchor; ldr r1, [r1]; cmp r0, #0;
beq; ldrh r0, [r0]; adds r0, r0, r1`, stored into a stack array slot). The draft copied the handle to `r1` and loaded
the anchor through `r0`; `greg`'s conflicts (`old_agbcc -dl -dg` run by hand, the app's dumps do not take agbcc) showed
the handle conflicting with hard `r0` because local-alloc had already given `r0` to two block-local values.

The source change, together (each alone did not help; the app's judge, 615 -> 0):

- the anchor's address and value share one local: `base = (u32)&anchor; base = *(u32 *)base;` instead of
  `base = anchor;` (no separate address pseudo left for local-alloc);
- the slot's shift and pointer after the join are function-level variables set again in a later arm
  (`k = i << 2; slot = (T **)((u8 *)slots + k); *slot = h;`, later `slot = &slots[(u8)(k = sel)];`): a variable that
  dies twice is allocated by global-alloc, after the handle.

Ablation on the exact source: one-step anchor load 615, plain later arm 615, plain first store 2530, an `s8` flag
instead of `s32` (`movs #1; rsbs`) 2170. Do-while fences that helped on the way were not needed at the end.

One function; the mechanism is read from the dumps of one compiler, the two-part rule is not tried elsewhere.
