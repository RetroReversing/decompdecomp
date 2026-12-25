---
title: A header pointer copied from the parameter before the parameter itself is walked (GCC 2.96, GBA)
kind: function
compiler: camelot-gcc (GCC 2.96) -O1 -mthumb -mthumb-interwork -freorder-blocks, with -O2's passes
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

An 80-instruction Thumb unpacker: a count in a header, then blocks of two big-endian words (checksum or size, length) and
their data. It starts `adds r5, r0, #0; adds r3, r5, #0; ldr r3, [r3, #4]` and has `movs r0, #0; b EPILOGUE` after `bx r1`.
The flags are the stand-in profile of `gba-gcc296-o2-passes-at-o1-keep-the-constant-arm.md` (`-O2`'s passes at `-O1`).

The source change, and the measured result before and after (scores, the judge used):

- The parameter is the cursor. `hdr = arg0; total = 0; arg0 += 8; count = hdr->n;` keeps the copy. With `p = arg0 + 8` in a
  local, cse reads the header through the incoming register.
- Each failing test returns by itself, `if (c) return 0;` twice, not `goto fail;`. With one label the failing arm is laid
  out behind the first test and its branch turned round.
- Each big-endian word is read into four byte locals and then put together, `a = *p++; .. d = *p++; (a << 24) | ..`. One
  expression with four `*p++` in it, or `v |= *p++ << 16;` steps, mixes the loads with the shifts.

| Source, under the profile above (isolated judge) | Score |
| --- | --- |
| saved best (byte locals, cursor local, `goto fail`) | 1535 |
| parameter walked | 710 |
| a return in each test | 835 |
| both | 0 |

The final C is 680 under plain `-O2`, 220 with `-freorder-blocks` added (a `movs r0, #0` above the first compare), and 0 with
`-O2`'s passes at `-O1`. The app recorded the function and its copy at another address as matched.

decomp-repair #5699 has both edits as rules, `thumb_header_then_parameter_walked` and `thumb_goto_final_return_copied`:
the saved best to 0 in two steps.

Failed experiments that would otherwise be repeated:

- At `-O2 -freorder-blocks`, fourteen shapes of the loop and its exits (nested `if`, `break`, one result local, `do`/`while`,
  `||`) are 220 to 2030: none keeps the constant below the compare.
- `total = 0` before the header copy, or after the step, is worse than between them (280 against 220 at that level).
- The work-RAM callee as a `long_call` symbol or as the fourth argument of the `_call_via_r3` thunk gives the same bytes
  here, so the score does not say which the source had.

What is controlled evidence and what is one function:

One function and its copy. The same C is also exact at plain `-O2` under a local GCC 3.0 build, which agrees with
`gba-gcc-296-near-misses-are-gcc-30.md`.
