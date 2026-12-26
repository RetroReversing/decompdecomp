---
title: A call's zero result that branches straight to the epilogue is a bare return
kind: finding
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: a 213-instruction N64 movement function
(profile above), saved best 10 with one differing row. After `jal query` the target has `beqz $v0, EPILOGUE`; every
other zero exit is `j EPILOGUE; addu $v0, $zero, $zero`. Ours branched to the first of those zero exits instead.

The source change, and the measured result before and after (scores, the judge used): the exit after the call is a bare
`return;` in the `s32` function (`$v0` still holds the call's zero), the others stay `return 0;`. 10 -> 0 on the saved best, 415 -> 0 on a clean
rewrite with `if (query(..) == 0) { return 0; }` (isolated judge, then the app's). decomp-repair rule `zero_call_result_bare_return` (#6304)
makes the edit when the target shows both exits.

Failed experiments that would otherwise be repeated:
- `hit = query(..); if (hit == 0) return hit;`: identical code to `return 0;` (cse knows the value).
- One `ret` local and `goto out; .. out: return ret;`: the branch is right, but `ret` lives across blocks, the two address
  locals are scheduled after the call and swap registers (785 to 995).
- An `if (query(..)) { .. } return 0;` nest: 10, the branch goes to the shared zero exit.
- A `u8` return type for the function: no change.

What is controlled evidence and what is one function: one function; the variants above were judged on the same rewrite.
In that function the vector rotation was nested expressions with the repeated sum written twice (`w.y = v.y * c + (v.x * s2 + v.z * c2) * -s`),
not a temporary for the sum: 1450 -> 645, then the two cosines in locals set beside the copy 645 -> 415 (all rows but the branch).
