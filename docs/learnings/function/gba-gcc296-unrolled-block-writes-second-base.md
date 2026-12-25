---
title: Eight block writes summed over a stepped buffer: sums from a second pointer, one shared zero result, a forwarded address (GBA, GCC 2.96)
kind: function
compiler: camelot-gcc -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 92-instruction Thumb function of a game built by
GCC 3.0 (docs/learnings/finding/gba-gcc-296-near-misses-are-gcc-30.md). It copies a header into a buffer, writes eight blocks
of 0x2000 bytes with a call each, sums the results, leaves with 0 at two places when the sum is negative and returns
`sum >= 0`. Written plainly (`p += 0x2000;` between the calls, `if (n < 0) return 0;`) it scored 10 at the first compile
under a scratch GCC 3.0 `-O2`, two register rows left. Under 2.96 the same C scored 3965.

The source change, and the measured result before and after (the isolated judge; the app then recorded 0):

| rows left under 2.96 | change | score |
| --- | --- | --- |
| `movs r3, #0x80; lsls r3, #6; adds` where the target adds a pool word to a second pointer | `q = p; q += 0x10;` and `p = q + 0x3FF0;`, `q + 0x5FF0`, .. from the second step on | 3965 -> 1150 |
| `movs r0, #0; cmp r4, #0; blt` ahead of both exits, `mvns r0, r4; lsrs r0, r0, #0x1F` | one result local: `ok = n >= 0; out: return ok; fail: ok = 0; goto out;` | 1150 -> 200 |
| `ldr r1, =K` before `movs r2, #0xA4; adds r0, r6, #0` | the copy called through a `static inline` of three parameters, its address a literal | 200 -> 0 |

The last two alone, on the plain stepped pointer, leave 3080; the first then gives 0.

Failed experiments that would otherwise be repeated:

- `goto fail` with `fail: return 0;` and no shared result: 210, the `mvns r3, r4` register pair stays. Nested `if (n >= 0)` with
  a leading or trailing `return 0` is the same 210; `else ok = 0;` in each arm is 2550.
- `if (n < 0) return 0; return 1;`, `n < 0 ? 0 : 1` and `(u32) ~n >> 31` for the last line: 1150, as `return n >= 0;`.
- The literal address in a direct call, the symbol through the inline, and the copy returning `s32`: 200 each. Only the
  literal through the inline is exact.

decomp-repair: `thumb_sign_guards_shared_zero_result` and `thumb_pool_literal_second_argument_forwarded` (#5778) make the
second and third edits. The first needs arithmetic on the steps, which a rule cannot do; it is on the repair list.

What is controlled evidence and what is one function: each row is one edit on one source, in one function. The edits are
levers for judging GCC 3.0 code under 2.96, not evidence of how the original was written.
