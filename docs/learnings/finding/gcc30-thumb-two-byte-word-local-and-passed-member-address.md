---
title: GCC 3.0 Thumb, a byte-pair word is a u16 local, known zeros are literals, and a passed member address is held
kind: finding
compiler: gcc-3.0-gba -Os -mthumb
evidence: verified
date: 2026-12-26
---

Three functions of one program, gcc-3.0-gba `-Os -mthumb -mthumb-interwork -mcpu=arm7tdmi`, scores from the app's judge.

- A word built as `lo | (hi << 8)` is a `u16` local. m2c types it `s8` (from the byte loads); `s16` leaves an
  `lsls/asrs` pair (200 from exact). In the arm that tested it equal to zero, store the literal `0`, not the variable.
- In a search loop, a member's address passed to a call and read back afterwards is held in a pointer
  local (`p = &rec.id; f(&rec, s, p); if (*p == x)`), 1825 -> exact together with the callee declared `s32`, not `void`.
- A print loop with an inline escape that m2c reports as irreducible is a plain `while (*s != 0)` whose escape arm falls
  into the print without advancing; the colour attribute is `u16` (`s16` scores 870).

Failed: typing the byte-pair word `u32`/`s32` (575) or through an inline reader helper (820).

Rules: `m2c_byte_pair_word_in_byte_local`, `passed_member_address_read_back_pointer` (decomp-repair).
