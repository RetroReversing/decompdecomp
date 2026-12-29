---
title: old_agbcc: a value stored in a byte member and then shifted by 8 is read from the member, which decides the record pointer's register
kind: function
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-29
---

A 160-instruction GBA voice set-up (record pointers from a pointer global, a clamped sum, an interpolated `s8`, a
sample's start, middle and length), in a project whose default is `agbcc -mthumb-interwork -O2`. The saved best was 830
there and 825 under old_agbcc after many tries on m2c-style offsets.

**The source.** A plain typed rewrite scored 935 and had every row right but two groups:

- `lsls r0, r5, #1; adds r0, r0, r5; lsls r0, r0, #2; adds r0, r0, r1; adds r0, #0x30; ldrb r0, [r0, #6]` after
  `arg0 -= 4` is one 12-byte element of a pointed table, `tab[arg0 + 4].vol`. An inline array at 0x30 folds the 0x30
  into the 6 (`adds r1, #0x36`).
- `movs r1, #4; ldrsb r1, [r0, r1]; adds r1, #0x10; adds r1, r1, r2` with the ROM record's address in `r2` needs the
  record as a symbol (`wave = &D_08......;`; a literal is folded into the 0x10) and the sum as
  `(s8 *)wave + (pan->b + 0x10)`. That gives the right instructions with `r0` and `r1` exchanged from the interpolation
  on (1515), until the halfword stored between them shifts the byte just stored:
  `pan->a = pan->b = d; pan->pos = pan->b << 8;` instead of `d << 8`. 0.

**Why the read-back.** The machine code still shifts the register (`strb r1; strb r1; lsls r1, r1, #8`), so nothing
in the listing says "read back". In the allocation table the interpolated value has 9 references and `r0` with
`d << 8`, 8 references and `r1` with `pan->b << 8`, where `r0` is then taken by the record pointer.

**Undoing one thing from the exact C** (isolated judge, old_agbcc):

| change | score |
|---|---|
| `d << 8` for `pan->b << 8` | 1515 |
| the ROM record as a literal address | 975 |
| the sum written `pan->b + 0x10 + (s32)wave` | 930 |
| `vol = cmd[1] + tab[arg0 + 4].vol;` in one statement | 455 |

The exact C scores 2140 under agbcc.

**From the m2c-style best** four edits reach the same bytes: the pointer global read as a symbol (930 alone), the
read-back (825), the ROM address as a symbol (825), the sum in two statements (1395). No subset of them scores below 815.
decomp-repair #7887 makes them in two steps, 825 -> 815 -> 0: rule `thumb_rom_header_symbol_sum_and_byte_readback`, then
`thumb_double_pointer_local_as_pointer_global`, which now takes a read under a pointer cast, `(u8 *)*gp + k`.
