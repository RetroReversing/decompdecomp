---
title: Basic blocks alone reorder IDO's saved registers, an empty else on a range check gives two swaps back
kind: finding
compiler: IDO 5.3 -O2 -mips2
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 748-instruction N64 test of a sphere against one model part (`ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm
-Wab,-r4300_mul`): six box distances, a hit appended for each face within the radius, else a walk over the part's
display list that tests every triangle. Each of the eight hit appends ends with a capacity check that calls a report
function and steps the count back. With every type, loop and local right the finished C still differed only in
registers: two pairs of callee-saved registers were swapped (`$s3`/`$s4`, a vertex pointer and the hit count uopt
keeps in a register; `$s6`/`$s7`, a hoisted `0x80000000` and the matrix parameter).

The source change, and the measured result before and after (scores, the judge used):

Isolated judge, one change at a time; the running app then judged the last source.

- `if (count >= max) { report(..); count--; }` -> the same with an empty `else { }` on all eight checks: 465 -> 0.
  No instruction is added. The empty arm is a basic block of its own for uopt, and a value's priority is its uses
  over the number of blocks it lives in, so the two values that live through the early part fall just below their
  rivals (45.43 against 43 and 18.59 against 18.33 before).
- The same count of blocks from an inverted test with an empty first arm, or from
  `(count < max) ? 0 : (report(..), count--)`, is 0 as well, and so is a `do { } while (0)` around four or five of the
  eight appends. So the bytes tell how many blocks there were, not which spelling made them. The author's was probably
  a macro; the empty `else` is scaffolding and the function's note says so.

Steps that mattered before it, from a typed rewrite at 19265:

- the command words `u32`, the box through a pointer to the member: 14241.
- the absolute value compared with the integer `0`, `((x) > 0) ? (x) : -(x)`: 10951. The int literal is a float zero of
  its own, so the target has two zero registers.
- the vertex table in a local set before the point is scaled, while the segment offset still reads the member: 1947.
- the 16-entry index table cleared with the counter of the mesh loop below it, not the inner loop's: 469. With a
  counter of its own the frame and the registers differ.

Failed experiments that would otherwise be repeated:

- For the last 465: `++count >= max`, the negated test, a comma body, other `continue` places, an empty `else` on one
  box test or on the hit tests: all unchanged. A `do { } while (0)` around all eight appends: 3696. The absolute value
  with an `else`, inverted, or as a `goto`: thousands.
- `ido-7.1` with the source at 465: 2685.

What is controlled evidence and what is one function:

The block count as the cause is controlled within this function (four spellings that add blocks and no code give the
same bytes, those that add none change nothing). That a macro was the origin is a guess.

From m2c's draft: 47390 -> 0 by library steps in stages (RetroReversing/decomp-repair #5983 has the rules added), with
two edits by hand: the capacity read through a second name of the same address, and the empty `else`.
