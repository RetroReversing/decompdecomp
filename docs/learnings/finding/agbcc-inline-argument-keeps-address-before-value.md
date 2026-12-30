---
title: agbcc: a static inline helper fixes the order of an address and a value, and keeps a member address unfolded
kind: finding
compiler: old_agbcc -mthumb-interwork -O2, agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-30
---

What the function (or case) looked like and the exact compiler and flags: GBA functions where the target differs
from a direct spelling only in order. Three shapes:

- `movs r1, #1` before `ldr r0, =flag` for a store of a constant to a global (ours loads the address first);
- `ldr rA, =symbol; movs r1, #0x90; lsls r1, r1, #1; adds r5, r0, r1` for a member's address, where `&symbol.member`
  folds to one pool word;
- `ldr r1, =record` before `ldr r0, =basePointer` in `base[record.index]`.

The source change, and the measured result before and after (scores, the judge used): the app's judge.

- `static inline void SetFlag(s32 v) { flag = v; }` called with the constant: 420 -> 0.
- `static inline void Load(u8 *dest, Table *table)` reading `table->index`, called with `&symbol` and the destination
  written as the argument expression: 3200 -> 0 with a 14-byte `memcpy` at `base + index * 14` (a struct of 14 bytes
  is rounded to 16, so it is not an array of that struct).
- `static inline Slot *Get(Slot *record) { Slot *base = pointer; return &base[record->index]; }` called with
  `&record`, and the add written `index * sizeof + (u32) base`: 445 -> 0.

Failed experiments that would otherwise be repeated: pointer locals for the same address are folded or reordered
(395 to 1700), and swapping the operands of a pointer add changes nothing (it is canonicalised).

What is controlled evidence and what is one function: the flag setter was changed alone. The other two are one
function each.
