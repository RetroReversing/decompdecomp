---
title: Transcribe the target's registers into locals when old_agbcc's handle resolves will not allocate
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

Large Thumb functions (240 to 354 instructions) of a GBA game that resolve several object handles
(`h ? *(u16 *)h + base : 0`), with the bank base, the handle and the result each in one register for the whole
function, and score digits counted by repeated subtraction. Their saved best (typed records, inline getters) had
the right program and hundreds of register rows, and notes called the resolve "inline asm only". It is not: plain C
gives it, when there is one C local per *register role* of the target instead of one per value.

The source change, and the measured result before and after (scores, the judge used):

The app's judge, five functions, all byte-identical afterwards: 1730 -> 0, 965 -> 0, 1465 -> 0, 1420 -> 0 and
1815 -> 0. A sixth went 955 -> 10. The recipe, in the order to apply it:

1. One `u32` local per target register role, one statement per instruction. `ldr r4, =base; ldr r4, [r4]` is
   `r4 = (u32)&base; r4 = *(u32 *)r4;`. Two values in the same register are the same variable.
2. A test that can never be true, `if ((u16)(u32)(x) & 0x10000) v = 0;`, between a load or copy and its use. It
   ends the block, so cse and combine leave the load or copy alone; combine folds the test and jump2 deletes it.
   After `o = *(u16 *)o;` it keeps the add's operands, and before the next `if (o)` it stops jump threading.
   - `x` must not be a value cse knows. Several tests in one block need a different `x` and a different bit
     (`0x10000 << k`), or a shared zero-extension or mask stays behind as `lsls`/`movs #0x80`.
   - Inside a loop, give every test its own bit: a mask used twice is hoisted and stays.
   - The test also makes a variable set twice, so loop.c does not hoist an address the target reloads each time.
   - A constant the target loads and then copies (`movs r2, #0; mov ip, r2`) needs the two-arm form with two
     different bits. cse follows a single test's taken path and still knows the constant.
3. Dead reads at the function's end keep the locals apart:
   `dead = dead2 + (u32)v; dead2 = dead;` for each `v`. Flow deletes them. Their order matters:
   `make_regs_eqv` takes the register with the later last use as canonical, so the copy the target uses goes after
   its source. Initialise every local that a path could leave unset.
4. A store the target makes to a high register and never reads (`mov r8, r3`) is a variable read only by a
   never-true test further on, past a label where cse has forgotten its value.
5. A copy `mov r9, ip` disappears when both ends may share a register. A never-true test that sets the source,
   then one that reads it, both after the copy, makes them conflict.
6. When only register rows remain, the order of allocation is `floor_log2(refs) * refs / live` (`-dg` dump). A
   `do { v = 0; } while (0);` around a statement naming only `v` adds one reference per nesting level: compute the
   nesting that puts the variables in the order r0, r1, r2, ... and only then run the fence search. If two variables
   of one register role compete, make them one variable; if a temporary is used too late, split it per block.
7. A compiler temporary can take the register instead: `x = (u16)(y + 8)` made its shift temporary in r0. Writing
   `y <<= 16; x = y >> 16;` with `y` the target's register put it in r1 and gave back r0 to its variable.
8. `do { m &= f; } while (0);` stops regmove from swapping the destination of `ands`/`orrs`.

Failed experiments that would otherwise be repeated:

- One accumulating dead read (`dead += v`) for all variables, or dead reads in the wrong order: the copies merge.
- `volatile` locals: they go to the stack.
- A fence search before the structure is right: it stopped at 8240 on the last function, which needed the merges of
  step 6 first (6400, 555, then 0 with computed nestings).
- `beq` onto a lone `b` (a resolve as one arm of an if whose other arm sets 0): still 10, in two functions. Solved
  since: `agbcc-dead-noreturn-call-keeps-beq-on-b.md`.

What is controlled evidence and what is one function:

Steps 1, 2, 3, 6 and 8 were needed in every one of the five matches. Steps 4, 5 and 7 come from the last function only.
The rewritten sources read worse than the originals can have been: they show the bytes are reachable from C, not how
the game was written.
