---
title: A script command adapted from its twin had lost a whole getter chain (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
families: narrow_call_widen
---

What the function (or case) looked like and the exact compiler and flags:

A 96-instruction N64 script command, KMC GCC 2.7.2 `-G0 -mips3 -mgp32 -mfp32 -O2`: it reads fields from a script
record through one getter returning `s16` (`sll 16; sra 16` after each `jal`) and passes nine values to one call.
The saved best (1420) was adapted from a matched twin that is 94% similar and 9 instructions shorter.

The source change, and the measured result before and after (scores, the judge used):

Count the `jal`s before tuning a twin's C. The target has two lookup chains (`h(g(f(p), field(3)))` and the same with
field 4) where the twin has one, and the fields' numbers are shifted. With both chains and the callee's parameters as
`s32`: 1420 -> 0 at the first compile (fast_judge, then the app). Results kept in `s32` locals and calls written
straight in the argument list give the same bytes.

From m2c's own draft with the getter's matched `s16` prototype, `narrow_call_widen` six times is exact too:
2675 -> 2120 -> 1665 -> 1300 -> 795 -> 370 -> 0.

Failed experiments that would otherwise be repeated:

- `prove_chain --families all` from the twin's C stops at 1335 after 400 variants: no family adds the missing calls.
- The same draft without the getter's prototype (implicit `int`) stops at 200: the last call's `sll; sra` is missing.
- `s16` locals for the results: 2675 (with the prototype).

What is controlled evidence and what is one function:

One function; the edits from the draft are each a library step with its score.
