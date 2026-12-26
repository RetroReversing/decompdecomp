---
title: A cursor stepped before each continue is allocated earlier than one stepped in the for header
kind: finding
compiler: SN64 GCC 2.8.1 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

A 299-instruction sweep over 18-byte records, with four `continue`s in the loop. Every remaining row (22, score 110) was
one exchange of saved registers: the target has the stepped record pointer in `$s3` and a hoisted record address in `$s4`.

The source change, and the measured result before and after (scores, the judge used):

110 -> 0 (fast_judge and the app): `for (n--; n != -1; p++, n--) { if (A) continue; ... }` became
`for (n--; n != -1; n--) { if (A) { p++; continue; } ... p++; }`, with the step before every `continue`.

flow.c counts each `p++` as two references weighted by the loop's depth, before the copies are cross-jumped into one
after reload. The instructions are the same, only the priority differs. The header form gives the pointer 14 references
over 213 insns (priority 0.20), below the address's 32 over 382 (0.42), so the address took the first free register.
Three more copies give 26 references (0.47 against the address's 0.40 in that dump), four give 30 (0.53 against 0.39):
above the address, still below the next value (0.54).

How to find it: from the allocation table (`passes.py`), work out the range of reference counts that puts the value where
the target has it, here 23 to 28. Then ask which source writes that many references without leaving instructions. A step
repeated on every path to the loop's end is one.

Failed experiments that would otherwise be repeated:

- Two extra copies instead of three: still 110. The step once at the end of the body, reached by `goto`: 110.
- `while (count--)` with the same steps: 1570 (the count is copied before the first test).
- From earlier attempts: a pointer local for the record (3225 and up), a second pointer local (840), the record indexed (4960).

What is controlled evidence and what is one function:

One function, matched. Three and four extra copies both give 0, so the bytes do not say whether the first `continue` had
its own step. decomp-repair rule `for_header_cursor_step_before_continues` makes the edit.
