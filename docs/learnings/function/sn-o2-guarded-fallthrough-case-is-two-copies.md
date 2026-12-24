---
title: A guarded case that falls into the next one can be two copies of its body
kind: function
compiler: sn-n64-281
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 520-instruction message screen of an N64 game, SN GCC 2.8.1 `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float
-mfp64`. A button poll in a `do` loop switches on a state; the target's jump table sends one state into the middle of
another state's arm, past its `if (arg1 == 1)` test. That reads like `case 1: if (arg1 != 1) { break; } case 4: ...`.

The source change, and the measured result before and after (scores, the judge used):

Written as two cases that each hold the whole body (`case 1: if (arg1 == 1) { BODY } break; case 4: BODY break;`),
judge worker: 1025 -> 0. The jump pass cross-jumps the copies, so the table still enters one run from both labels, but
the flow pass has already counted the global's reads twice. The fallthrough spelling left the read global's address
behind another hoisted address in allocation priority, and every value behind them one register off. Rule
`guarded_fallthrough_case_duplicate` writes it.

The other step: `done = 1; if (f() == 1) { .. } else { .. }` written with `done = 1;` at the start of each arm
(2845 -> 0 from the exact source; the family `surrounding_run_into_arms` already does it).

Failed experiments that would otherwise be repeated:

`done++` for `done = 1`, `do { } while (0)` around either store, and `u8`/`s8`/`u16` types for the loop flag did not
give the two separate constant loads the fallthrough spelling lacked.

What is controlled evidence and what is one function:

One function. The allocation effect was measured with the judge and `passes.py`; that the second copy's reads are what
raise the priority is read from the reference counts, not from a controlled test.
