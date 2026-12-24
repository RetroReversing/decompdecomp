---
title: IDO -O2 variadic out-pointer reader, a dead cursor step and a lifted last rounding mean void
kind: function
compiler: IDO 7.1 -O2 -mips2
evidence: observation
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 128-instruction record getter of an N64 flight game, IDO 7.1 `-O2 -mips2 -G 0 -non_shared -Xcpluscomm
-Wab,-r4300_mul`. It stores `$a1..$a3` to their homes, starts `$v0` at the third one, and has nine arms `if (mask & K)`
that round `$v0` up to 4, load a pointer through it, step it and store one field through the pointer. m2c drafts it with
fixed parameters (`s8 arg2, s32 arg3`), `cur = &arg2;`, two temporaries an arm and `return var_v0;`. Two things in the
last arm look odd: its `addiu; and $v0` stands above the test, and its `addiu $v0, $v0, 4` is dead.

The source change, and the measured result before and after (scores, the judge used):

```c
void f(u32 id, s32 mask, ...) {     /* void, not s32 */
    ...
    if (mask & 1) *va_arg(ap, s16 *) = rec->a;      /* all nine arms alike */
```

with `va_arg` as a comma form: round `ap` in place, `ap += 4`, read at `ap - 4`. `fast_judge.py`, exact confirmed by the app:

| source | score |
|---|---|
| m2c's draft | 7880 |
| `...` prototype alone | 5150 |
| rounding, step and read as statements | 915 |
| comma form in every arm, `s32` return type with no `return` | 120 |
| the same, `void` | 0 |

With `s32`, `$v0` is live at `jr $ra`, so as1 may not lift the last arm's `and $v0, $t8, $a0` above the test it skips.
As `void` nothing reads `$v0` there and it is lifted (hypothesis: as1's source was not read). IDO keeps the dead step
of the comma form by itself.

decomp-repair: `ido_vararg_out_pointer_reader` takes the untouched draft to 0 in one child; `valueless_return_void`
is the 120 -> 0 step.

Failed experiments that would otherwise be repeated:

Keeping `s32` and writing the last arm by hand with the rounding above its test: 130, 30 with an empty `if (ap) {}` after
it, 25 with the rounding in two statements, and then about 1,000 spellings of that arm that never moved the five
temporary-register rows. `return ap;`: 750. The dead step and the lifted rounding were the evidence for `void`.

What is controlled evidence and what is one function:

One function. The `s32`/`void` pair (120 against 0) differs in nothing else.
