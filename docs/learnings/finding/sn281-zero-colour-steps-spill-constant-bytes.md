---
title: Constant colour bytes in one-byte frame slots, with dead lbu loads, are bytes stepped by zero
kind: finding
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

Two N64 ribbon effects by the same hand, 612 and 570 instructions (A and B below; profile above, unchanged by the
matches). Colour bytes (`0xA0`, `0x13`, `0xFF`) are set once before two nested loops and packed into vertices or passed
to calls. How to recognise it in the target:

- each byte is stored once (`sb`) to a frame slot of its own, one byte apart in declaration order, although the value
  never changes: a local that is only ever a literal has no slot;
- inside the loop the slot is read by an `lbu` whose register nothing uses, or whose copy (`addu $t1, $s6, $zero`) is
  dead, with no `sb` after it;
- another byte beside them, here alpha, does have the whole `lbu; subu; sb` step, so the draft shows one step of four.

The source change, and the measured result before and after (scores, the judge used):

Every byte gets a step local, set to 0 before the loops, and is stepped where alpha is:

    u8 red, green, blue, alpha;
    u8 redStep, greenStep, blueStep, alphaStep;
    redStep = 0; greenStep = 0; blueStep = 0;
    ...
    red -= redStep; green -= greenStep; blue -= blueStep; alpha -= alphaStep;

Both functions match (isolated judge 0, then the app's): A from a saved best of 5648, B from 2615 (the app had recorded
6515). Other edits were needed too. The matched C with one thing undone, isolated judge:

| undone | A | B |
|---|---|---|
| the zero steps | 6383 | 9243 |
| `volatile u8 red, green` in their place | 5304 | not tried |
| `r1 = red -= redStep;` for `r1 = red; red -= redStep;` | does not apply | 4457 |
| the literal `2.0f` read by its address | 1942 | 2247 |
| the vertex total stepped in the body, not the `for` header | 896 | 4328 |

**The edit alone can make the score worse.** On B's draft (a backward-`goto` outer loop, floats read by address) the zero
steps alone went 2615 -> 3325. They paid only on a clean rewrite with a `for` loop and the literals in place, so don't
reject them, or offer them to a search, as a single step on a draft.

Slot width tells how the byte is used. `r1 = red - redStep; red = r1;` gave four-byte slots (2173 on B); the copy first
and then the step, `r1 = red; red -= redStep;`, gave the target's one-byte slots (1188, and 508 with alpha stepped first).

Where the steps stand matters as well: in B they follow the first two vertex calls, which take `alpha` itself. Before
those calls, with alpha's old value in a local, it stayed at 310.

Failed experiments that would otherwise be repeated:

- `volatile` on the colour locals: it buys the slots but not the match, and the locals are not hardware registers.
- Copying each byte back after its copy (`d0 = r; r = d0;`): it buys the slots in one draft
  (`constant-local-copy-back-keeps-stack-slot.md`, which is B), but on the clean rewrite 9248, as if the steps were absent.

What is controlled evidence and what is one function:

The bytes are verified in two functions and the ablations are controlled. That the original source had step variables
which happen to be 0 is an **inference**: it explains the slots, the dead loads and alpha's real step together, but the
variables' names, types and existence can't be read from the bytes. The mechanism is not traced in the dumps either; the
likely one is that the second set stops the byte being treated as a constant, and the store back of a value just loaded
is removed after allocation. `zero-step-leaves-a-dead-halfword-load.md` is the same sign on a halfword field in SN GCC 2.7.2.
