---
title: A virtual call that rereads the object just stored, and iterator slot copies with the list head in its own two-word slot (1043 -> 0)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mfp64
evidence: verified
date: 2026-12-24
---

A 39-instruction N64 function (SN GCC 2.8.1, `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`) that stores an
object into a member, calls one of its virtual methods (a `{s16 delta; s16 index; fn}` table entry) for a name, formats
it and links itself into a global list. The target's frame is 0x50: seven slots 8 bytes apart at 0x10..0x40.

The source change, measured with the app's judge (saved m2c draft 1043 under the function's compiler):

- The virtual call reads the member back (`self->src->vt[2].fn((s8 *)self->src + self->src->vt[2].delta, &name)`), not
  the parameter; the target then loads through a copy of the parameter. m2c also scales the byte delta by 4 on a
  `void **`. Alone: 723 from 943.
- The iterator locals are two-word records, with the lowest one (which m2c drops because nobody reads it) declared
  first and copied last. The list head read before the insert is such a record too (`head.a = list;
  insert(self, &head.a);`): with it a plain `s32` the frame is 0x48 and the score 330.
- Both together: 0. The result slot the virtual method writes may stay a plain `s32`.

Failed experiments that would otherwise be repeated: the records without the member reread stay at 220-330.

What is controlled evidence and what is one function: one function; the two library rules
(`m2c_iterator_slot_copy_head_record`, `m2c_vcall_stored_object_reread`, RetroReversing/decomp-repair#5446) were
measured on its saved draft (320 and 723 alone, 0 chained).
