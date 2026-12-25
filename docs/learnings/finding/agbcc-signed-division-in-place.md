---
title: agbcc: a signed power-of-two division with a kept copy (`adds r1, r0, #0`) is a local divided in place
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-25
---

What the function looked like: a leaf that returns `(a * b) / 256` of two `s16` parameters as `s16`. After `muls r0, r1`
the target copies the product, `adds r1, r0, #0`, tests r0, adds the bias to the copy (`adds r1, #0xff`) and shifts it.

The source change: `return a * b / 256;` puts the bias on r0 itself and has no copy. The product in a local that is then
divided in place, `s32 t = a * b; t /= 256; return t;`, gives the copy. Measured with the pinned agbcc against the ROM's
bytes: 5 differing rows for the one-expression form, 0 in place. The app's judge accepted the second as byte-identical.

The function has a branch and no `bl`, and does not save `lr`: it was compiled with `-fprologue-bugfix` added for this
function only. Without that flag plain agbcc adds `push {lr}` and the pop, whichever way the division is written.

What is controlled evidence and what is one function: the two compiles differ only in that statement. One function;
the mechanism in the compiler was not looked up.
