---
title: bare pointer store as one-member struct lifts following pointer-global load
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-29
---

A 26-instruction function (`tarzan` `func_80236E70_code_80232018_BF808`) calls a helper if a global pointer is
non-null, then performs four global stores:

```c
D_80192318 = 0x20;
D_801922BC = 0;
*playerAnchorNode = 0;
M2C_FIELD(playerNode, s16 *, 0x142) = 0x100;
```

Under `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`, the baseline scored **525**: it loaded `playerAnchorNode`,
performed the two scalar stores and `*playerAnchorNode = 0`, then loaded `playerNode` (reusing `$v1`). The target
loads both `playerAnchorNode` (`$v1`) and `playerNode` (`$a0`) before the scalar stores.

The single source change: rewrite the bare dereference store as a one-member struct store,
`((struct { s16 f; } *)playerAnchorNode)->f = 0;` (equivalently `typedef struct { s16 f0; } PlayerAnchor;
extern PlayerAnchor *playerAnchorNode; playerAnchorNode->f0 = 0;`). Measured with `fast_judge` and confirmed in the
app: **525 -> 0** (keeping `M2C_FIELD` and every other line unchanged).

Hypothesis (not verified in compiler source): GCC 2.x treats the struct member store as `MEM_IN_STRUCT_P` in
`alias.c` / `sched.c`, allowing the scheduler to lift the following pointer-global load (`playerNode`) above the
earlier stores alongside `playerAnchorNode`.

Other results on the same function:
- Permuting the four stores alone (`*playerAnchorNode = 0` first): 225 (best of 24 permutations).
- Typing `playerNode` as a one-member struct (`PN *playerNode; playerNode->f142 = 0x100;`) before `*playerAnchorNode = 0`:
  60 (both pointers loaded early, but `$v1`/`$a0` swapped).
- `deref_member_store` (`src/modules/deref_member_store.rs`) emitted `[]` because it only fires when a scalar global
  appears within 6 lines after `*p = v;`, missing a following pointer-global store.

One function; `decomp-repair` JSON rule `deref_store_one_member_record` (RetroReversing/decomp-repair#7966) carries
the edit.
