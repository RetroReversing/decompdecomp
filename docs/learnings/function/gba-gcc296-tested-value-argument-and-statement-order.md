---
title: GCC 2.96, last register rows after a library chain: a tested value that is an argument, and three statement orders (GBA)
kind: function
compiler: camelot-gcc (GCC 2.96) -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks, or -O2's passes at -O1
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: four Thumb functions of one GBA cartridge, 62 to 88
instructions, tuned earlier under plain `-O2`. Re-judging the saved C under `-O2 -freorder-blocks` (A), or `-O2`'s passes at `-O1`
(C, gba-gcc296-o2-passes-at-o1-keep-the-constant-arm.md), and running `prove_chain.py --families all` from there left the
rows below. All four and their copies are recorded as matched.

The source change, and the measured result before and after (scores, the judge used; isolated judge, then the app recorded 0):

| profile, rows left | change | score |
| --- | --- | --- |
| C, `ldr r2, [r1, #0x4c]; cmp r2, r3` where ours has r3, before a call | the tested word is the call's third argument, and another one the last call's second | 90 -> 10 -> 0 |
| C, `adds r6, r1, #0` one row early at entry | the default set before the read it guards: `dir = -1; keys = g->keys;` | 65 -> 5 |
| C, `ldr r1, [r3, r2]` for `[r2, r3]` | the table's index in a local: `i = a * 4 + b; v = T[i];` | 5 -> 0 |
| A, `ldr r4, [r6]` for `[r5]`, two copies of one address | `buf += 0x20;` before the first read through the other copy, `n = *(s32 *)base;` | 5 -> 0 |
| A, `cmp r0, #0; ble` for `cmp r5, r8; bge` before a loop | the guard compares the counter, `if (i < n)`, not `if (n > 0)` | 450 -> 100 |

The rule for the argument: m2c only writes an argument the code sets up. A value that was loaded for a test straight into the
register of the next argument needs no set-up, so it is dropped. The callee's own code settles it: both callees read that register
before writing it.

The 100 left in the last row was not C: the function ends in `b`, and a halfword of zeros aligns the next one. `split_function` at
that halfword set it aside (gba-code-after-the-epilogue-is-reorder-blocks.md), and the same C was exact.

Failed experiments that would otherwise be repeated:

- The chain imitated the missing arguments' registers by reusing m2c's locals for unrelated values (710 -> 70). Clean C with a local
  for each value scored worse (90) and was one step from the match: read register rows at a call as a missing argument first.
- Twelve spellings of the table read and six of the entry, one at a time, never gave 0. The two changes above were needed together.
- A record store that the chain had made a byte store (`strb` for `str`) hid in a 320: `s32` in its record gave 120.

What is controlled evidence and what is one function: each row is one edit on one function; the copies are the same code.
