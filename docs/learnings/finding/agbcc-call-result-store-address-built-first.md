---
title: agbcc builds the address of a plain `*(T *)ADDR = f()` after the call; a pointer local builds it first
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: controlled
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:
A GBA affine-matrix setup (110 instructions, agbcc -mthumb-interwork -O2): four calls whose results are stored at
fixed RAM halfwords, then two reference-point sums read them back. The target loads each store's address before its
call (`ldr r0, =ADDR; mov sl, r0; ...; bl f`) and reads a sine and a cosine as `[base]` and `[base + 0x80]`.

The source change, and the measured result before and after (scores, the judge used):
The app's judge, from the m2c draft at 2960.
- `p = (u16 *)ADDR; *p = f(x);` for each store (rule `thumb_call_result_store_through_address_local`): 2475. Later
  reads may keep the literal spelling.
- The two literal ROM reads as `extern const s16 T[]; T[0]`, `T[64]` (rule `thumb_rom_table_reads_from_one_base`):
  1690 with the above; `repeated_wide_literal_spill_local` and friends then reach 0.
- `(0x7800 - a * 120) - D - b * 80` compiled `0x7800 - D` first. Staging the first difference in a local inside the
  expression (`(x = 0x7800 - a * 120) - D - b * 80`, one local per sum) keeps the target's order; the library's
  `temporary_hoist` and `assignment_at_use` steps reach it.

Failed experiments that would otherwise be repeated:
- A struct member or one-element array store at the literal address, and an `s16`/`s32`/`u32` return type of the
  callee, did not move the address before the call.
- The table as a `u8` array read through `const s16 *` casts: 1220 where the `s16` array gives 30.
- A `s16 *t` local pointing at the table in place of the symbol: 920 where the symbol gives 0.

What is controlled evidence and what is one function:
Each change was judged separately, on this one function.
