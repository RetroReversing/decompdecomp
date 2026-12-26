---
title: a switch constant hoisted and the next one not is a loop insn count that narrow locals make
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 60-instruction polling state machine (`for (;;) { switch (state) { case 0..2 } }`, `s16 state`, three calls) whose target
holds the switch's `1` and a literal `-1` in saved registers but reloads `2` at its compare. Written plainly, both `1` and
`2` were hoisted (754). The saved best (40) had five dead `u8` counters and a named `-1`, and two rows of prologue order left.

What decides it (loop.c `move_movables`): a movable goes out when `threshold * savings * lifetime >= insn_count`. The
threshold here is 61 with a call in the loop and drops by 3 per register moved, so `1` out and `2` in means 59 to 61 real
insns at loop time. `passes.py CAND.c --save DIR` writes the count and each decision to `F.loop`.

What adds insns that no later pass keeps:

| edit | real insns |
| --- | --- |
| plain source, `s32 r`, `s8 t` | 50 |
| `s16 r` for a call result only tested with `r & 0x4000`, `r & 0x8000` | 55 |
| and `s16 t` for the byte result | 57 |
| and `if (r & A) state--; else if (r & B) state++; else return 1;` instead of early `continue`s and a shared label | 59, exact |

Combine folds the sign extensions into the `andi`, so the types show nowhere else. Fourteen hundred other spellings of the arms
(nested `if`, inner `switch`, dead `state++` before a return, a `default`) without the narrow locals reached 700 at best.
Read the count first, then look for narrow locals; don't pad the loop.

decomp-repair #6410, `polled_status_bit_tests_s16_chain` (40 -> 0).
