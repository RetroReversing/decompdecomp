---
title: sn281 self product and accumulated call argument
kind: function
compiler: SN64 gcc 2.8.1 -G0 -mips3 -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 133-instruction record setup in an N64 game, in a range whose profile is KMC GCC 2.7.2. The C exact under SN64
2.8.1 (`-G0 -mips3 -O2`) scores 1665 under the range's profile, so the profile was changed for this function only.

The source change, and the measured result before and after (scores, the judge used):

From the saved machine draft (1100 under SN), the app's judge:

- `v + v * 4` as `v * 5`, and `x + x * 0x10` as `x * 0x11`: 900.
- Two neighbouring byte globals read through a struct cast of the named symbol whose address the target loads
  (`lbu 0x14` and `lbu 0x15` off one register): 220. A subscript of the symbol, `((unsigned char *) sym)[0x14]`,
  folds the offset into the address and scored 650 in the finished source.
- `f(sum + a + b)` with `sum` not read again as `sum += a; f(sum + b);`: 160.
- The m2c goto loop as a `while`: 0.

A rewrite from the target matched too. Its one non-obvious point: two scaled totals need a local each (`total`,
`total2`); one reused local did not match.

Failed experiments that would otherwise be repeated:

A `static inline` helper for the repeated three-random-roll expression: 1765.

What is controlled evidence and what is one function:

All of it is one function.
