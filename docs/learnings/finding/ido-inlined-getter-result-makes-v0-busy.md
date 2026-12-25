---
title: IDO -O2, a loop's vtable pointer in $v1 where every spelling gives $v0: it is read through an inlined getter, whose result makes $v0 busy (15 -> 0)
kind: finding
compiler: ido-7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-25
families: [ido_vcall_inline_vtable_getter_v0_busy]
---

What the function (or case) looked like and the exact compiler and flags:

The loop of `experiment/ido-loop-vtable-pointer-v1.md` (31 instructions, Aero Fighters Assault, the profile above): for
each object pointer of an owner that is not NULL, clear a byte and make one virtual call. Three register rows were left,
the vtable pointer in `$v0` where the target has `$v1` (`lw $v1, 0xB8($a1); lh $t6, 0x48($v1); lw $t9, 0x4C($v1)`).

The rule:

`finding/ido-empty-if-on-call-result-makes-v0-busy.md` says uopt forbids `$v0` in a block that reads a call's result.
Here no call comes before the block. The result of an **inlined** function counts too: `cfe` inlines a `static __inline`
function at `-O2`, and reading its result forbids `$v0` in that block with no instruction emitted (that it goes through
the same return-register variable is a hypothesis). A C++ class would have such an accessor, so this is plausible source,
unlike an empty `if`.

The source change, and the measured result before and after (scores, the judge used):

```c
static __inline u8 *getVtable(u8 *obj) { return *(u8 **) (obj + 0xB8); }
...
M2C_FIELD(o, s8 *, 4) = 0;
M2C_FIELD(getVtable(o), void (**)(void *, void *), 0x4C)(M2C_FIELD(getVtable(o), s16 *, 0x48) + o + 8, o);
```

From the saved best (`fast_judge`, then the app's `compile_and_diff`, which recorded the match):

- the getter alone 50; with the callee typed `void` 35; with the double `do { } while (0)` round the cursor's start
  opened 20; with the `u8` local for the count gone (the member read at each test) **0**.
- The callee typed `void` alone, no getter: 15. From the 0, the callee back to `s32`: 20 (the count, reloaded in the
  block after the call, moves from `$v0` to `$v1`).

decomp-repair rule `ido_vcall_inline_vtable_getter_v0_busy` makes all four edits as one child: 15 -> 0, and 35 -> 0 from
the best's plain form.

Failed experiments that would otherwise be repeated:

- About 6,000 judged spellings with no getter: loops, declaration orders, callee types, `do { } while (0)` round every
  span, an empty `if` on the count, the index, the object or the vtable pointer: 15 at best.
- An empty `if (r) {}` on the call's own result: `r` lives round the loop and gets a stack home (extra instructions).
- The getter's result kept in a local (`v = getVtable(o); v[9].f(..)`): 15, the same as no getter. An inlined setter
  that stores the byte and returns the vtable pointer it read before the store is also 0; one that returns the object
  or its base part is not.
- C++ under `ido-7.1-ncc` with a `static inline` helper: 20 at best, `$v0` again and the `this` sum's operands swapped.
- An indexed `for` with the getter: 50 (the index and cursor registers exchanged); the cursor stays explicit.

What is controlled evidence and what is one function:

The scores are controlled ablations on one function. The object as the call's second argument is still needed for its
`$a1` in this form. Next to try the getter on: other rows with a lone pointer in `$v1` and nothing in `$v0`.
