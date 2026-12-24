---
title: a self-linked list head in a constructor needs a record view with the type stored first (SN GCC 2.8.1)
kind: function
compiler: SN GCC 2.8.1 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 146-instruction N64 builder, `void f(void)`: one static object with a list sentinel at +8 (`next`, `prev`) and a
type pointer at +0x10, nine `init(obj, x, y)` calls, then nine `{Obj *obj; u8 a, b, c;}` records. The target stores
`sw $v0, 0x10($v1)`, then `addiu $v0, $v1, 8; sw $v0, 4($v0); sw $v0, 8($v1)`. The project compiler was KMC GCC
2.7.2; the function matches only under the SN GCC profile above (per function).

The source change, and the measured result before and after (scores, the judge used):

The m2c draft under that profile was 1065 (app judge; 8860 under the old profile). The draft spells
`t = &D + 8;` (on a word-sized `extern M2C_UNK`, which is +0x20) before the first type store and every field as a
byte offset. A typed record view of the object, `obj->type = A; t = &obj->next; t->prev = t; obj->next = t;
obj->type = B;`, is 0. The nine records stay as the draft wrote them (`M2C_FIELD(&REC, .., 4)`).

Failed experiments that would otherwise be repeated:

- `(s8 *)&D + 8` alone, or `extern s8 D[]`: 1065. The offsets must be members.
- Byte offsets with the type store first and then `t = (s8 *)&D + 8`: 1210.
- The record view with `t = &obj->next` before the first type store: 730.
- prove_chain with every family (250 judged) reached 250 and no further.

What is controlled evidence and what is one function:

One function. The rule `self_linked_list_record_view` (decomp-repair) writes the whole change as one child, which
judged 0 from the draft.
