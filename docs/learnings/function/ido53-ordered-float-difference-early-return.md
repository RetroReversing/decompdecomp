---
title: IDO 5.3 scheduling of a float difference before an ordered early return
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-27
---

A scalar geometric helper returns a single-precision difference when the
distance is less than a supplied limit, and positive zero otherwise. In
the 30-instruction target, `c.lt.s` precedes an unconditional `sub.s`
and `bc1f`. The true path moves the difference to the return register.
The false path writes zero to the return register, and the return
instruction restores the stack pointer in its delay slot.

The application judge scored the if/else assignment followed by a final
return at 185. Hoisting the subtraction and returning its local directly
from the true arm gave a linked byte match at score 0.

```c
float difference;
difference = limit - distance;
if (distance < limit) {
    return difference;
}
return 0.0f;
```

A ternary and a separately staged difference followed by if/else
assignments each scored 185. Returning zero early on the negated test
scored 320. A jump to a shared return or assigning zero on the negated
test scored 525. The ordered comparison preserves the positive-zero
return when either operand is NaN.

The compiler, flags, operands, and preceding calculation were fixed
across these comparisons. The experiment measures scheduling and
return-register layout in one function.
