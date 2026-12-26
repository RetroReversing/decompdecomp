---
title: libultra n_alAudioFrame, a register plateau at 25: three edits that only pay off together (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

libultra's `n_alAudioFrame` (90 instructions, one client) under `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`. The saved best stayed at 25 through long register searches: rows
only after the last `jal`, where the target has the global record in `$a0` and its member in `$v1`.

The source change, and the measured result before and after (scores, the judge used):

Written from the SDK's own shape on typed records (`while (client->samplesLeft - syn->curSamples < outLen)`, an early `return`
in the empty test, `syn->curSamples += nOut;`) it judged 10 at the first compile. The last two rows were two `move`s in the
prologue: they follow the order of the initialised declarations, `cmdlEnd` before `lOutBuf` (0, in the app, byte-identical).

From the saved best the smallest edits are three: the step `p = G; t = p->m; p->m = t + n;` as `G->m += n;`, the entry test's arm
with its own `return v;`, and m2c's `goto` loop as a `do`.

| edits | score |
|---|---|
| step | 35 |
| guard return | 25 |
| loop | 65 |
| loop and guard | 25 |
| step and loop | 40 |
| all three | 0 |

The second `return` is one more use of the returned local, which decides `$s2` against `$s3`.

What would find it next time: decomp-repair rule `global_member_step_guard_return_loop` (#6258). For a libultra name, write the SDK's
body first.
