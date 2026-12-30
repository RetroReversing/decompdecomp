---
title: agbcc arm two returns work in place
kind: finding
compiler: agbcc_arm -mthumb-interwork -O2
evidence: observation
date: 2026-12-30
---

What the function looked like: a 14-instruction ARM leaf (`agbcc_arm -mthumb-interwork -O2`) returning its byte
argument, inverted unless it is 0 or 0xFF. The target tests with `orrs r2, r2, r3` and then works on the argument's own
register: `mvneq r0, r0; andeq r0, r0, #0xff`.

The source change: two returns, `if ((c == 0) | (c == 0xFF)) return c; else return ~c;`. Score 10 -> 0, app's judge.

Failed: the conditional expression assigned back and then returned (10: `mvneq r3, r0; andeq r0, r3, #0xff`); `if (!(a
| b)) c = ~c; return c;` (the inversion is computed unconditionally, before the frame push); `return !(..) ? ~c : c;`
and `do { if (..) break; c = ~c; } while (0);` did not match either.

Evidence: one function.
