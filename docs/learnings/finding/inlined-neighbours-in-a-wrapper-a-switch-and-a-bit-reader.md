---
title: three more shapes of a matched neighbour inlined in its caller (matrix wrapper, switch arms, unused result)
kind: finding
compiler: KMC GCC 2.7.2; SN GCC 2.8.1
evidence: observation
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: open functions of two games, the first three `-G0 -mips3 -mgp32
-mfp32 -O2` (KMC GCC 2.7.2), the last `-G0 -mips3 -O2` (SN GCC 2.8.1). Scores are the app's judge; the source is `app/twin_inlined.py`'s own.

1. The library's fixed-point wrapper round a float matrix builder (`f(Mtx *m, ...) { float mf[4][4]; fF(mf, ...); toFixed(mf, m); }`): m2c
   makes a scalar of each element that is set, and none is the matrix. One local `float mf[4][4]`: 2623 to 0.
2. A bit reader inlined twice, the first time for its effect: GCC drops what makes the unused result (63 to 83 % of the instructions stay) but
   no load, store or call. `count - 1` in the reader and `i - 2` in the caller mean `i - 1` was passed. From the loops written out, 1110, to 40;
   then the library's `entry_parameter_copy`: 0.
3. A five-case `switch` with three neighbours inlined (find, create, remove by id): all three become calls with the original's arguments, 4962
   (3670 with the fit before) to 3355. With the three calls alone and every loop still m2c's the score is higher (4447), so the score does not
   show the calls are right; the registers do once the loops are `for` loops.
4. A frame record's words that m2c declared `s32` because they are only copied are floats where the matched record's members are: a conversion
   less at each copy (3445 to 2845, with the caller's own word of the record set after the call that fills it).

How an inlined body differs from the matched function:
- its first call's argument and the copies of its parameters stand among the caller's instructions, up to a call further back;
- the caller's next call can hold the body's last store in its delay slot;
- an outer loop's head and second counter can stand between its first instructions.

What is controlled evidence and what is one function: one function each; the homemade versions of 1 and 2 are compiled in
`tests/test_twin_inlined.py`.
