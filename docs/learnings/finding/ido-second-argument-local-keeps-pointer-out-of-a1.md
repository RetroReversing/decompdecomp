---
title: IDO uopt puts a pointer passed as an argument in $a1 or $a2 (never $v0/$v1); a second-argument local read in the same block forbids $a1, and empty tests stop constant hoists
kind: finding
compiler: ido-7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: controlled
date: 2026-12-25
families: [ido_second_argument_local_blocks_a1, ido_first_use_cost_empty_param_tests]
---

What the function (or case) looked like and the exact compiler and flags:

An N64 nearest-object search (210 instructions, not a leaf, the flags above): four loops over a manager's object
arrays, each `if (a[i] != NULL && ...) { d = distance(self, a[i]); if (d < best) {..} }`. The best (120) had every
instruction right and 24 register rows: the manager pointer, loaded from its global before and in the loops
(`lw $a2, ($s2)`) and passed once (`move $a0, $a2`), was in `$a1`.

The rule (read from uopt's allocator, `cupcosts` and `globalcolor` in uoptreg2.c of the n64decomp/ido decompilation, and
checked with the listing build's `-Wo,-zdbug:5`; `passes.py` prints the same colouring, priorities and all, locally):

- A value passed as an argument anywhere never takes `$v0` or `$v1`, though its `forbidden` list doesn't name them:
  registers that can't carry an argument cost 1e20 for it (`regscantpass`). It prefers the register it is passed in. The
  manager pointer is passed first, but `$a0` was forbidden (the loop's element, passed first to another call, overlaps it
  and is coloured before it), so it took the next one, `$a1`.
- It takes `$a2` only when `$a1` is forbidden too: a value coloured *earlier* (higher priority) that lives in one of the
  same blocks must hold `$a1`. An unused second parameter does not do it (its priority, 0.17, is far below the
  pointer's 13.8, so it is coloured after and moves itself).
- A local is one live range over the whole function, webs and all. The element that two loops test and then pass
  *second* is coloured before the pointer (priority 30) and must be in `$a1`. As one named local, it can also be
  read in a block of the pointer's: `slot = *(s32 *) mgr; if (slot) {}`. The branch is removed by uopt and the dead load by
  as1, so nothing is emitted, but the ranges now overlap.
- uopt charges the first use of each callee-saved register 0.25 of a move per basic block of the function (at least 4, at
  most 60). A draft with too few blocks hoists `0.0f` and `1` out of the loops into `$f22` and `$s5`, where the target
  loads them at each use (`mtc1 $zero, $f4` before each compare). Empty tests of a parameter add blocks and emit nothing.

The source change, and the measured result before and after (scores, the judge used):

```c
mgr = gManager;
slot = M2C_FIELD(mgr, void **, 0x6F94); if (slot) {}      /* once, where mgr is first loaded for the first loop */
...
slot = M2C_FIELD((gManager + byteOff), void **, 0x7050);  /* loops 2 and 4 */
if ((slot != NULL) && (getStat(slot) > 0.0f)) {
```

120 -> 0, fast_judge and the app's `compile_and_diff`. `if (slot) {}` alone (uninitialised) or a read of any member is as
good; the place can be either arm that loads `mgr` before the loops, or before the first loop.

The empty tests, by count (`if (arg0 == NULL) {}` right after the first assignment):
- The same body written with plain `for` loops and struct members: 0 to 7 tests 2459, 8 to 12 tests 397.
- The matched source: 0 to 5 tests 2091, 6 to 8 tests 0.
So the threshold depends on how many blocks the source already has; eight was enough for both. With eight, the plain `for`
source also had the last loop's float in `$f2` with its spill, without the empty `if (best2 < dist) {}` the draft needed.

The decomp-repair rules `ido_second_argument_local_blocks_a1` (120 -> 0, one child) and
`ido_first_use_cost_empty_param_tests` (2459 -> 397, one child) make these edits.

Failed experiments that would otherwise be repeated:

- The pointer's spellings: assigned in the loop condition or after the step, one variable a loop, an early copy, K&R
  prototypes, more empty `if`s in the loops: all 120 or worse. A junk second argument to the call that takes the
  pointer does move it to `$a2`, but its load is emitted (260).
- An unused second parameter read by an empty `if` in either arm or before the first loop: 120 (615 after the arm's use).
- `slot` given a value uopt already has (`mgr`, `arg0`, `nearest`, `NULL`) and tested: 120, copy propagation folds it.
  Without the `if`: 120.
- The read inside a loop, or before the third: 220 to 1309. The read after `nearest = mgr + K` in an arm: 360 to 615.
- Only the last loop using the local: 15. A dead pad local kept beside it: 2 (the frame).
- Accessors as C++ inline members under `ido-7.1-ncc`: 2934 to 3829. `-g3`, `-O3`, ido-5.3: no better.

What is controlled evidence and what is one function:

Controlled on one function: the pointer moves exactly when the local overlaps it, and the hoists stop exactly at a
block count. The costs are read from a decompilation of uopt; that `regscantpass` holds `$v0` and `$v1` is inferred from
the listing (neither is forbidden, neither is taken). The empty tests and the extra read are scaffolding: the original
probably had the blocks from inlined accessors.
