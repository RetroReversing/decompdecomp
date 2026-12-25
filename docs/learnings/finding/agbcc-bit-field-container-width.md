---
title: agbcc: a sprite x bit-field needs a u32 container; a u16 one keeps the value it is compared with in a register
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-25
---

What the function looked like: a GBA routine that scrolls the sprites of an OAM buffer. A loop reads a step from a
`u16` table, compares it with 0xFFFF and adds it to several entries' 9-bit x field (`lsls #0x17`, `lsrs #0x17`, `adds`,
`ands` with 0x1FF, `ands` with 0xFFFFFE00, `orrs`, `strh`). The target reads the step again with `ldrh` before each add.

The source change: the sprite record's first word declared as one u32 of bit-fields,
`u32 attr0 : 16; u32 x : 9; u32 attr1 : 7;`, instead of `u16 x : 9; u16 attr1 : 7;`.
Both store the field with `strh`, so the store does not say which container it was. With `u16 x : 9` agbcc loads the
step once, keeps it in r3 for every add, and spills one word less. Measured with the pinned agbcc against the ROM's
bytes: u16 containers 73 differing rows, u32 containers 0. The app's judge then accepted the u32 source as
byte-identical.

What is controlled evidence and what is one function: only the container type of `x` and `attr1` was changed between the
two compiles. It is one function; which pass keeps the value was not looked up.
