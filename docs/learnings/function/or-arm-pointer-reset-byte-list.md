---
title: m2c re-sets a store pointer in an || arm: store through the address, byte list typed u8 (SN GCC 2.8.1)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

A function of about 120 instructions that collects ids into a 100-byte stack list in one loop and writes some of them
backwards to an output array in a second one. m2c's draft, after searching, held the list as `s32[26]` and copied the
branch delay slot's address into the second operand of an `||`:

```c
var_v0 = (list) - (-n);
v = table[i];
if (recs[v].unk28 != 0 || ((var_v0 = (list) + n, (i < limit) != 0))) {
    *var_v0 = v;
```

Fix: `u8 list[100]` (the draft's word stride was wrong), `if (recs[v].unk28 != 0 || i < limit) list[n++] = v;`, and
the same for the second loop (`out[k--] = list[n]`). The loops stay `while (1) { if (..) break; .. }`: a `for` scored
1175 and 1300 where these scored 0. A `flag = 0; if (s == 9) flag = f(p) != 0; if (!flag)` guard and a
`static __inline__` predicate for it compile the same.

Measured (exact judge): from the source just before the loop-1 step, 725; with the store through the address (rule
`or_arm_pointer_reassigned_store`) 95; then `local_web_split` 0. From the saved best the steps left out one at a time
scored: loop 1 510, loop 2 685, typed records instead of a base-pointer local 1024, switch-arm statement order 180,
`do {} while (0)` fences 210.

Failed: dropping only the second pointer assignment and keeping `*var_v0` (940); the library chain from the saved best
(1514 -> 1494).

One function; the rule also makes no child on the exact source.
