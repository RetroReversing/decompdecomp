---
title: inlined copies scheduled into each other, found by what they store
kind: finding
compiler: SN GCC 2.8.1, KMC GCC 2.7.2
evidence: observation
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: SN GCC 2.8.1 `-O2 -mfp32`, a 1100 instruction transform builder with
five products of 4x4 matrices and three rotation builders inlined; KMC GCC 2.7.2 `-G0 -mips3 -mgp32 -mfp32 -O2`, a collision step with one
20 store function inlined twice, once through a merged tail. No inlined body is a run of instructions there (`app/twin_inlined.py` finds
none), but every store of it is: the same expression once the function's parameters are read as what the caller passed
(`app/twin_stores.py`). Scores are the app's judge.

1. The transform builder: draft 83640; the five products and two of the rotations as calls of `static __inline__` copies of their matched C 33099.
   - A value the function loads back, the caller has in a register: a product fed to the next one reads the stored values, not memory.
     Compare a load with what was last stored at that address.
   - What the copies are given is one local array each. m2c names every word of it (`sp50`, `sp54`, ...).
   - The matched C's own tricks do harm in a copy: numbers read from a global or held in a local, `do { x; } while (0)` fences. As matched
     118954, with literals and the fences open 33099.
   - Then the library's rule `inline_helper_float_array_record_member`, applied by hand to the product: 2585.
2. The collision step: draft 17673, its own C fitted 12434. The two copies as calls 19680, their body written in place on what each call would
   have passed, with one set of locals for both, 4486, fitted 1988. So the original wrote the statements out: a call gives each copy locals of its own.

Failed experiments that would otherwise be repeated:
- Looking for small functions first: a product with a vector is found eight times inside the products of matrices. The largest go first, and
  each has its own share of the search.
- Fitting only the source with the calls: where the copies found are not the original's, the draft fitted alone comes closer (5964 against 8979).
  Both are fitted and the closer one kept.

What is controlled evidence and what is one function: one function each.
