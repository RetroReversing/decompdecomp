---
title: Thumb m2c drafts step ahead of a nested read, hoist cursors above calls and step halfword cursors in bytes
kind: finding
compiler: gcc-3.0-gba
evidence: verified
date: 2026-12-26
---

Five 40 to 46 instruction functions of a GBA cheat device, `gcc-3.0-gba -Os -mthumb -mthumb-interwork
-mcpu=arm7tdmi`, all judged by the app's judge. Plain typed C matched each at the first few compiles; the m2c drafts
did not, for reasons in the draft rather than the compiler:

- `p += 1; f(x, g(y, *p));` reads the next element: the target loads before it steps. `f(x, g(y, *p++));`.
  Rule `arm_step_into_nested_argument_read`.
- A run of stores at fixed addresses (an OAM entry) needs a local record pointer set at the head of the function, and
  a byte value kept as a word parameter masked at the store (`y & 0xFF`), not a `u8` parameter. Rule
  `arm_fixed_address_run_through_base_local` (one draft 2340 -> 0, another 660 -> 0 after a narrow widening).
- A cursor computed from the parameters sits below the `strlen` call in the source, with the shifted tile attribute in
  an `s16` local between them (3140 -> 150; the halfword step then gives 0). Rule
  `thumb_shifted_attribute_and_cursor_after_length_call`.
- A rectangle fill is two `while (n--)` loops, with the row skip and the fill value in locals before the first row and
  a word-sized row count (4370 -> 0). Rule `thumb_m2c_rect_fill_rows_as_while_counts`.

Failed: the same fill with only one of the two locals (1865 and 1645), a `u16` row count (2815), and `-O2` for the
text printer and the fill (365 and 2365 where `-Os` is exact).

One program: controlled on these five functions only.
