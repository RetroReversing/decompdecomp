---
title: a second printf-style formatter at -O1 without -g: a braced-if output macro, a staged digit step and an output pointer copy (63673 to 0)
kind: function
compiler: KMC GCC 2.7.2 -O1 -G0 -mips3 -mgp32 -mfp32
evidence: verified
date: 2026-12-24
---

What the function looked like: an 807-instruction printf-style formatter in an N64 game, the sibling of
"a printf-style formatter at -O1 without -g" (same output macro, flags and conversions). Its profile said `-O1 -g`.

The source change, and the measured result (app's judge worker):
- A typed rewrite from the assembly (switches, `va_arg` macro, the idioms of the sibling entry): 11898 at `-O1`
  (30217 at `-O2`). `-g` removed is part of the match: the exact C scores 1120 with `-g`.
- Nested `if`s for `isSigned && v < 0`, the flag loop as a label and `goto`, `if ((c = *fmt++) != '%') { ...;
  continue; }` and spill slots by declaration order (signed, base, float, count): 5120.
- The output macro as a braced `if (--cnt == 0) { flush(c); } else { *ptr++ = c; }` and not `do { } while (0)`:
  5120 -> 395.
- `{ s32 step = width * 10 - '0'; width = step + c; }` in both digit loops: two statements on `width` scored 25 per
  loop, `width * 10 - '0' + c` 400 for both (decomp-repair `decimal_digit_step_staged`).
- In the `e` case, `out = s;` before the sign test and `out` passed to both calls (325 -> 70 at that step).
- A digits pointer of the `f` case as its own block local, not sharing the precision's variable: 20 -> 0.

Failed experiments that would otherwise be repeated: `for (;;)` with `continue` for the flag loop (1020);
`static __inline__` for the output macro (18614); the `g` case sharing the `f` case's double (115).

What is controlled evidence and what is one function: one function, exact in the app's judge worker.
