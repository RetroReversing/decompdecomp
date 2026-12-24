---
title: goto search loop with the counter step in both arms is a for loop with cursor steps in its header
kind: function
compiler: sn-n64-281
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 66-instruction record lookup by id and name in an N64 game, filed under gcc-2.7.2-kmc with an m2c draft. It is exact
under `sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64` (per-function profile). The draft was
`if (A != B) { i += 1; goto next; } i += 1; ...; next: q += 0x28; p += 0x28; if (i >= n) goto out; goto loop;`.

The source change, and the measured result before and after (scores, the judge used):

`for (; i < n; i++, p++) { if (rec->id == *id && strncmp(...) == 0) { ...; return rec; } }` over a typed record
pointer: 2156 (saved best, KMC) to 0 on the first compile. Library chain from the draft under SN:
goto_backward_loop, m2c_field_offset_pointer_fold, inferred_record_layout (3433 -> 920), then decomp-repair rule
`goto_skip_counter_both_arms_for` (920 -> 0).

Failed experiments that would otherwise be repeated:

The same typed source under gcc-2.7.2-kmc scored 2747: the target keeps the `%hi` parts of three globals in saved
registers, which that profile did not do. The `for` loop with the cursor step left at the end of the body scored 430;
it has to be in the header. The untouched draft with only the loop rewritten (two cursors, `M2C_FIELD` reads) scored
1935, and the library chain from there stopped at 650.

What is controlled evidence and what is one function:

One function; scores from the app's judge (`fast_judge.py`, and the recorded match).
