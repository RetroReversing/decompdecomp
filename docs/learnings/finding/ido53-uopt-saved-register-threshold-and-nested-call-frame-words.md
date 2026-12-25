---
title: IDO 5.3 -O2 in a large function, when a value gets a saved register and which statements cost a frame word below the locals
kind: finding
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: controlled
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

Functions of 1100 to 1600 instructions with many calls (an actor update, a vehicle update), IDO 5.3 `-O2 -mips2`,
C written like cfront output (virtual calls through `{s16 d; s16 i; void *f;}` tables). Two kinds of difference stayed
after the code was right: a float kept in memory where the target has it in `$f20`/`$f22` (or the reverse), and a
frame one or two words larger than the target's with every `addiu $aN, $sp, K` shifted. Both follow rules of `uopt`,
read from its decompiled source (n64decomp/ido, `uoptreg2.c`, `uopttemp.c`) and then measured.

The source change, and the measured result before and after (scores, the judge used):

1. Opening a callee-saved register has a price. The first candidate to use one must save more than
   `0.25 x (basic blocks of the function)`, clamped to 4..60, where a use counts 10 per loop level it sits in. A
   function with 240 or more blocks pays 60. Once a register is open, any later candidate that does not interfere takes
   it free. Measured: two floats used in two loops (2 x 30 = 60, not more than 60) stay in memory; the same two floats
   also assigned once outside the loops (63) get `$f20` and `$f22`. So the source's loop floats must be the SAME two
   locals in both loops and at their one use outside: separate locals per loop put all of them in memory (score 7871
   against 24603 for the split version, scratch judge).
2. A call written inside another call's argument list costs a word of frame directly below the last declared local.
   The words are pooled over the function: it pays for its worst statement, so deleting one such statement shows
   nothing. Measured on tiny functions and on a 1172-instruction one:
   - 0 words: `x = g();`, `if (g() != 0)`, `if (a && g())`, `n = g(); f(n);`, `v = c ? a : b;`
   - 1 word: `f(g())`, `f(1, g())`, `if (f(g()))`, `v = !g();`, `v = a || b;`, `v = a && b;`, `f(c ? a : b)`,
     `x += g();`, `a = b = g();`, `g() + g()`
   - 2 words: `f(g(), g())`, `f(g(g()))`
   A frame that is K words too large with nothing else wrong: write every nested call as `t = g(); f(t);` with
   function-level locals, all of them at once. A local declared in an inner block (`{ s32 q; ... }`) takes a word of
   its own, never shared with another block's.
3. The other words below the declared locals are `uopt`'s own: one per expression saved across basic blocks (a
   basic block ends at every call), handed out before registers are coloured, so a value that ends up in a register
   still left its word in the frame; and one per strength-reduced induction value.
4. Float constants: `t = 90.0f; t *= d[i]; x = dir[i].x * (0, t) + px;` loads the constant before the element, where
   `dir[i].x * (d[i] * 90.0f)` loads it after. An integer literal in a float product (`2 * arg2`) is converted once
   and shared.

Failed experiments that would otherwise be repeated:

- Reordering the declarations of the loop floats, `register`, and block-local copies: none moves a float into a saved
  register while its uses add up to no more than the price above.
- Hoisting one nested call: no change (pooled words). Hoist them all.
- A `do { } while (0)` fence round each virtual call changes which register holds the table pointer (`$v0` inside a
  fence, a saved register without) but not the frame.

What is controlled evidence and what is one function:

Rules 1 and 2 were measured by single changes in cut-down functions under the app's judge for `ido-5.3` (frame size
and saved registers read from the compiled rows). Rule 2 closed a 1172-instruction vehicle update at 0 (from 738);
rule 1 explained the float registers of a 1548-instruction one that is not matched yet. Rule 3 is read from the source
and agrees with the measured counts; its ordering was not isolated. Rule 4 is one function. Whether IDO 7.1's `uopt`
has the same price was not measured.
