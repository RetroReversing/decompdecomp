---
title: Words of an extent its own flow never reaches are another function, and compilers move loads above the frame
kind: finding
compiler: every MIPS compiler (IDO, KMC GCC, SN GCC, EGCS)
evidence: observation
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

Extents in two N64 games (SN GCC 2.8.1 `-G0 -O2`; KMC GCC 2.7.2 `-G0 -mips3 -mgp32 -mfp32 -O2`) held two to five
functions: a body, then `jr $ra; move $v0,$zero`, another framed body, a frameless static constructor, `jr $ra; nop`.
Only pointers reach the later ones, so no call named them. Others ran past a `for (;;)` with no return into the next
frame, or past its dead epilogue over padding and data. One started five words late: the scheduler had put a global's
`lwc1`, `mtc1 $zero` and `c.lt.s` above `addiu $sp`, so its first block's `bc1f` tested a condition nothing in it set.

The source change, and the measured result before and after (scores, the judge used):

None in the C: the boundary changed. The agents who cut these reported 960 over 36 attempts, and 2,991 for the late
start, before the change and an exact match at the first compile after it.

Follow the first word's branches, jumps, switch tables and returns with their delay slots (app/extent_entries.py).
Over 230 MIPS ROM projects, read only, 227,141 matched functions are the control, since their extents are proven:
- a framed, frameless or value-returning function after the body: none;
- `jr $ra; nop` after the body: 35, all in two IDO 7.1 games, where it is the function's own (IDO writes a second return
  after a body whose last statement is `return`). So that pair alone never proves another function;
- a dead epilogue that gives back the function's own frame: 615, its own as well;
- a start that reads a register nobody set, which the words just before it set: 2, and both listings show the start
  really is two words late (the C had matched by reading an uninitialised local).
Among 258,375 open functions 314 hold another function (148 with a frame right after the body) and 43 start late.

Failed experiments that would otherwise be repeated:

Reading a switch's table only from the segments left every overlay switch unresolved, and so its cases looked
unreachable; the function's own ROM offset has it. A table whose address is built before a loop, in a register of its
own, needs the pair looked up from the `addu`, not beside the load.

What is controlled evidence and what is one function:

The counts are a survey, not a controlled test. That a cut is right was judged only on the functions agents cut.
