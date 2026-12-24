---
title: Never-true arms choose reload's registers, PRE's loads and a high register for a local (Thumb)
kind: finding
compiler: old_agbcc -mthumb-interwork -O2 (GBA)
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

Four Thumb functions of 200 to 622 instructions, `old_agbcc -mthumb-interwork -O2`, stuck on register rows after the
recipe of `agbcc-register-transcription.md` or before it. The tool in each is a never-true test,
`if ((u16)(u32)(x) & (0x10000 << k)) ...;`: combine folds it to zero, and jump2 removes the arm only after register
allocation and reload have seen it. What the arm holds decides what it changes.

The source change, and the measured result before and after (scores, the judge used):

All four reached 0 in the app's judge. The steps, measured in the isolated judge:
- *Reload rotation, one step* (622 instructions, the last steps 65 -> 0): an arm that stores a constant into a local
  living in a **stack slot** takes one reload register and leaves no instruction. This moves the round robin
  (`agbcc-reload-round-robin-constant-locals.md`) without needing a constant the target really has. The store must be
  live: before an unconditional overwrite flow deletes it and nothing moves, so put it where the slot is still read.
- *Which registers rotate* (same function, 895 -> 65): only registers reload had to spill somewhere are in the
  rotation (`Spilling reg N` in the greg dump). To get r3/r4 instead of r2 at one instruction, keep r2 busy across it:
  an arm just after it that reads the local held in r2 (`t0 = cursor + tbl; if (never) done = t2;`).
- *PRE and a literal address* (266 instructions, 2325 -> 25): gcse hoisted a global's address load above a loop. Load
  it only on the other arm of a never-true test and it stays below. The tested value must not be the one loaded just
  before the test.
- *PRE and a member read again later* (242 instructions, 610 -> 305): the halfword was kept across blocks in one
  register and the `lsls`/`lsrs #16` pair was missing. A `u16` store through another pointer in an arm between the two
  reads kills the expression, the later block gets its own copy and the pair comes back. Two nested `do { } while (0)`
  around one store of that value then swapped r8 and r12 (305 -> 235).
- *A short local in r12* (same function): the block's value had to be in r12 with r0-r7 free. The value went into a
  local reused in an arm at the end of the function, where seven volatile loads are live together with it. It then
  conflicts with every low register. The depth of `do { } while (0)` around the counter's initialiser keeps the
  counter low (4330 -> 150), and storing the counter instead of that local in the earlier kill arm gave 0.
- *A saved register with no visible use* (200 instructions): a `u8 z = 0` at the top of a loop, used later as
  `t0 = 0x14 | z`, takes the high register the prologue saves; combine folds the `|`.

Failed experiments that would otherwise be repeated:

- An arm storing to a parameter that has a stack slot works like the first step, but moves the slots too as soon as a
  parameter's references outnumber the other's; two such arms went from 10 to 972.
- A never-true test between the last load and an `adds` swaps the operands of the add (5 rows).
- A test on the loop counter inside its loop changes the counter's own register.
- Random search of `do { } while (0)` depths was worse than computing them from the allocator's priority
  (`floor_log2(refs) * refs / live`) and the greg dump.

What is controlled evidence and what is one function:

The first step was also enough for a second function in the isolated judge (65 -> 0). The others are one function each.
The effect on `Spilling reg` and on the register chosen was read in the greg dumps; that gcse is the pass that moves the
two loads is read from the output and the compiler source, not from a gcse dump.
