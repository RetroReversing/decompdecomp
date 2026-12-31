---
title: IDO unsigned post-decrement while changes the entry comparison result register
kind: finding
compiler: IDO 5.3 / IDO 7.1 -O2 -mips1
evidence: observation
date: 2026-12-31
---

A pointer-draining loop matched when its expanded entry guard and tail retest were written as one unsigned
post-decrement `while` condition. The prior source was already within two register differences of the target.
This is an observed source-shape effect, not a compiler-source explanation of register allocation.

The case was a 91-instruction N64 world-rendering routine. The score-10 source used an early return for an
empty range, a separate initial pointer decrement, and a `do` loop whose final statement compared the old
pointer value, decremented it, and broke when it was below the bound. The exact source expressed those tests
in one `while` header. The loop body, bounds, unsigned address comparisons, and pre-existing declarations were
retained; no new or padding local was added.

These abstract schematics show the tested wrapper change, without the private function or its body:

```c
if ((u32)cursor < (u32)limit) return;
cursor--;
do {
    /* unchanged body */
    if ((u32)cursor-- < (u32)limit) break;
} while (1);
```

```c
while ((u32)cursor-- >= (u32)limit) {
    /* unchanged body */
}
```

The comparison uses the old pointer value; the body sees the decremented pointer. Replacing it with a
pre-decrement test would be a different change. In the measured function the cursor was a local whose address
did not escape, and there was no following use of it after the loop. The schematics describe that case rather
than assert a general refactoring equivalence: the failed test in the `while` still decrements the local.

| Source form | IDO 7.1 score | IDO 5.3 score |
| --- | ---: | ---: |
| Earlier enclosing-guard candidate | 70 | 70 |
| Early-return / initial-decrement / tail-retest candidate | 10 | 10 |
| Single unsigned post-decrement `while` | Not measured | **0** |

Full profiles:

- IDO 7.1: `-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`
- IDO 5.3: `-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul`

The isolated comparison is the score-10 source versus the single `while`, both under the fixed IDO 5.3 profile.
The older score-70 form included other source differences and is only historical profile-comparison context.
The canonical `while` was not compiled under IDO 7.1, so this does not show that version 5.3 is required or that
7.1 cannot match it.

In the retained score-10 diff, only the entry unsigned comparison and its conditional branch used `$at` where
the target used `$v0`; the tail comparison already used `$v0`. The single-`while` source matched all 91 target
instructions. The app separately verified and saved that source/profile pair and confirmed matched score 0.
No allocator pass or compiler intermediate representation was inspected, so the reason for the changed result
register remains unproven. The evidence is one controlled source comparison and its exact endpoint, not a synthetic regression
test or a universal loop-selection rule.

The related repair family is `guarded_retest_loop_as_while`; its implementation is handled separately.
The existing [KMC guarded-loop case](../function/ring-walk-and-guarded-loop-whiles-kmc.md) has different source
conditions and a different compiler. For keeping useful source alternatives across profile trials, see
[retesting canonical source](ido-retest-canonical-source-after-profile-change.md).
No ROM bytes, extracted assembly, private function C, or rendering data are included here.
