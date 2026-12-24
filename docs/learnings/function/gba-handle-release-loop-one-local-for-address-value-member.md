---
title: GBA loop releasing handles: one local for a global's address, its value and a stored member
kind: function
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-24
---

A 52-instruction GBA loop that releases each listed item through a call returning a handle, rebases the handle on a
relocation base (`ldr r1, =base; ldr r1, [r1]; cmp r0, #0; ldrh r0, [r0]; adds r0, r0, r1`) and stores a member
through it. The saved best kept the handle in another register (`adds r1, r0, #0` after the `bl`).

Edits, app judge, 310 to 0 (no child of 244 library variants improved on the 310 source):

- Resolve the handle as the matched sibling's inline does: 250.
- Read the global through a local that holds its address, then its value, and reuse that local for the member stored
  through the handle (`x = (u32)&G; x = *(u32 *)x; base = x; ... x = obj->f; *(s32 *)(e + 0x78) = x;`). Removing it
  from the final source gives 730. This keeps the address out of `r0`, so the call's result stays there.
- Element access as `At(list->items, o)` with `o = i * 4` in a local (`lsls r5; adds r0, r1, #4; adds r0, r0, r5`):
  without it 1015.
- The call through a forwarding `static inline` (argument set-up order): without it 60.
- The handle read as `*(vu16 *)`: without it 10. The library's `thumb_handle_resolve_bit16_zero_base` closes those
  10 rows too.

Scaffolding the match relies on: the `do { } while (0)` round the loop body (30 without it), a `goto`-shaped loop and
the `vu16` read.

The reused local is the rule `thumb_global_read_and_store_through_one_local` (the source before it 730, its child 0).
This is one function; the ablations are controlled, the register explanation is not traced in the compiler.
