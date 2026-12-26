---
title: an unread float-to-unsigned conversion in a loop leaves its hoisted 2^31 and a parameter's register
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: observation
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

A 148-instruction N64 effect function: one arm calls a drawing function in a loop, the other scales a ratio of two
fields by 255.0f into a byte. Before the loop the target loads 2^31 (`lui` 0x4F00, `mtc1`) into a callee-saved float
register that nothing in the loop needs, and keeps the first parameter in a saved register through the loop though the
loop never reads it. The saved draft imitated both with hand-expanded conversions, a duplicated call and fences (520).

The source change, and the measured result before and after (scores, the judge used):

The app's judge, 520 -> 0. The conversions written plainly, the loop a `for`, and the byte local of the other arm also
set in the loop and not read there: `v = p->a / p->b;` with `u8 v` at function scope. The conversion of a float to an
unsigned type is expanded with 2^31 as its bound; the conversion itself is deleted as dead, the constant hoisted out of
the loop stays, and the parameter it read keeps its longer life. That the source had this statement is inferred: no
instruction shows it.

Failed experiments that would otherwise be repeated:

The loop's own unsigned-to-float conversion cannot give the constant. Without the unread statement the parameter does
not get the saved register.

What is controlled evidence and what is one function:

One function; which pass deletes the conversion was not checked in a dump. The repair request is 1798259187-2497.
