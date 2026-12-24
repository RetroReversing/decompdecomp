---
title: Two switch cases with one body over an unsigned subject (and an unknown symbol added as a word)
kind: function
compiler: SN GCC 2.8.1 -O2
evidence: verified
date: 2026-12-24
---

A 63-instruction loader of an N64 game (`-G0 -mips3 -O2 -mfp64`): `flags & 7` picks a raw read (values 0 and 1) or a
decompression through a staging buffer (2), then a fix-up call. The target dispatches `beq v,1; beqz v; beq v,2` with
no `bltz` and no `sltiu`, and both raw values jump to one copy of the read.

The source change, and the measured result before and after (the app's judge):

- m2c's `if ((v != 1) && (v != 0)) { if (v != 2) {} else {..} } else {..}` as `switch ((u32) v)` with `case 1:` and
  `case 0:` each holding the same statements (GCC cross-jumps them): 2710 -> 425.
- `index + &sym` with `extern M2C_UNK sym;` as `index + (u8 *) &sym` (the draft's sum scales by 4): -> 205.
- The staging buffer's global, `extern s32 G;` used as `G + 4` and `G + (size - 0x10000)`, declared `u8 *`: the offset
  is computed before the base is added: -> 0.

Failed experiments that would otherwise be repeated: a signed subject adds `bltz` (510); grouped `case 0: case 1:`
adds `sltiu` (865); `(size - 0x10000) + G` moves the loads apart (485); a `volatile` on the saved and restored global
keeps its zero store out of the call's delay slot (205 -> 365).

Verified on one function. decomp-repair rules `ne_pair_empty_third_unsigned_switch`,
`unknown_symbol_address_byte_add`, `word_global_offset_base_pointer` take the m2c draft to 0 by themselves.
