---
title: A halfword saved from a global through a word local loads lh, not lhu (SN GCC 2.8.1)
kind: function
compiler: SN GCC 2.8.1 (sn-n64-281)
evidence: verified
date: 2026-12-24
---

A 41-instruction list-item activation routine (N64): unlink a node, insert the item into another list, save a global
halfword into the item, then overwrite the global with a constant passed to the next call. It was recorded under KMC
GCC 2.7.2 (best 1523); a typed rewrite under `sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`
scored 222 at once.

Measured with the app's judge under that profile:

- `item->value = rec.value; rec.value = -0xA0;` compiles the read as `lhu` (the target has `lh`): 200.
- `{ s32 copied_word = rec.value; item->value = copied_word; }` loads `lh`: 0.
- Reusing one `s32 value` for the saved halfword and then for the constant: 42 (register rows: the global's address
  and the second list copy trade `$v0` and `$v1`). Two locals: 0.
- The stack list slots are written `slots[3] = slots[4] = slots[1] = item; slots[5] = head + 8;`, then after the call
  `slots[2] = slots[3]; slots[0] = slots[1];`, the shape of its matched sibling.

The rule `halfword_member_copy_through_word` (decomp-repair) writes the staged copy. `prove_chain --families all`
found no improving child of 357 before it. One function; the `lh`/`lhu` difference is what generalises.
