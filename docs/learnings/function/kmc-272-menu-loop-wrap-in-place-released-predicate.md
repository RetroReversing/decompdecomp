---
title: Menu loop: the wrap tests belong to the cursor itself, and a released-button test is a u8 inline predicate
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-26
---

A 114-instruction N64 menu loop. The saved best (4118) was m2c's: `t = sel + f(0); if (t < 0) sel = n - 1; else sel = t
& -(t < (n & 0xFFFF));` and a flag set to 1, 0 and 1 around a pad test. Written from the target it was exact in the first batch:

- `s16 cur; u16 n; cur += f(0); if (cur < 0) { cur = n - 1; } else if (cur >= n) { cur = 0; }`, with f returning `s8`;
  2048 alone from the draft. Under a `static inline s16 wrap(s16 v, u16 n)`, either ending: 1171;
- `beqz G; li 1; ..; move 0; .. sb $zero, G; li 1; andi 0xFF; beqz`: `static inline u8 released(void)` that clears the
  flag and returns 1 (3233 alone);
- the item table as records `{ void (*fn)(void); u16 id; u16 pad; }`, counted by `while (T[n].id) n++;` (3608 alone).

f typed `s32`, as its matched C has it, scored 200 more: the caller sign-extends the byte itself (`sll 24; sra 24`),
so its file declared the function `s8`.

From the saved best the library's chain (all families, `--combine 8`, 3000 variants) went 4118 -> 165 with no hand edit; the
new rule `m2c_wrapped_step_in_place` gives 150 and `signed_byte_prototype_minus_one_unsigned` 0. A default cap of 400 stops at 2353.
