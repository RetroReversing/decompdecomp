---
title: Solve agbcc register rows from the allocation table, one conflict or one priority at a time
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

Two GBA functions whose only differences were registers, after thousands of random spellings and do-while(0) depths had
found nothing. A: 222 instructions, the same "resolve a handle, set one bit through it" fourteen times. B: a two-arm
clamp that subtracts a step from a byte member. old_agbcc -mthumb-interwork -O2. What worked was reading `c.i.greg`
(old-agbcc-greg-order-and-fences.md), writing down which pseudo the target has in which register, and adding only what
that order needs.

The source change, and the measured result before and after (scores, the judge used):

A, 110 to 0, exact in the app. The target has the address of the relocation base in r2, an array pointer in r3, and the
loaded base in r4 at some sites and r1 at others:

- Sites with r4 share one function-level `u32 B`; the others have a `u32 b` of their own. Being one pseudo, `B`
  conflicts with the array pointer, so r3 is refused at the sites where r3 is free too.
- `B` also has to refuse r1, which only holds a mask later: `if ((u16)B & 0x10000) o = 0;` after the store keeps it live
  over the mask and emits nothing. It works after the `if (o) { ... }`; inside that arm it was folded away. With `o`
  local to the site and dead there it stays the same program.
- At the one site where reload needs r4 for a byte, that test must be left out. With it reload took r5 (80 points).
- The two pointers have to be allocated before `B`. `do { b = *bank; } while (0)` 14 deep and `do { h = arr[i]; } while
  (0)` 5 deep, only at the sites with their own `b`, raise them over it. The depths came from
  `floor_log2(refs) * refs / live` in the table, not from a search; 12 and 13 deep are too few.
- `p = &o` has to come after those loops, or `o` goes to the stack (3085).

B, 280 to 0, exact in the app:

- Both arms compute `st = c - *q;` themselves and jump2 merges them. A `goto` into the second arm costs a reload.
- The member is written plainly, with no pointer local: gcse makes the second copy of its address (`adds r3, r1, #0`).
- `find_reg` avoids a register that a lower-priority conflicting pseudo prefers, and a parameter prefers the register
  it arrives in. The local that the target has in r1 gets it only by being copied from that parameter, so the `else`
  branch uses the same `st` as the first one.
- `if ((u16)st & 0x40000) st += step;` after the join keeps the `st = step` copy.

Failed experiments that would otherwise be repeated:

- A: raising the pointers with weighted never-true tests of them (`(u16)(u32)bank & 0x10000`) does nothing, because cse
  knows they are constant addresses and folds the test. Fences round `b = *bank` with no `bank` local add a second copy
  of the address (7935).
- B: `({ ... })` for the shared arm, and a pointer local for the member.
- A `beq` onto a lone `b` (ten points in many functions of this compiler) is not a register problem: no scope or
  allocation edit moves it. jump2 threads every branch to a label whose next instruction is a jump followed at once by
  its barrier. Another session closed these with a never-true call of a function type that does not return at the end
  of the arm before the `else` (`typedef const volatile DeadFn DeadEnd; if ((u16)base & 0x20000) ((DeadEnd *)base)();`);
  on one function that, with two scopes round a store, took the ten-point source left here to exact.
- A long branch (`bne; b`) that needs a longer estimate than the code has: agbcc counts 2 bytes too many for each
  literal pool's alignment and end, for `ldrsb` with a register clobber and for `ldrsh` with a register index, and per
  line for inline assembly. Nothing else in plain C adds length without code.

What is controlled evidence and what is one function:

The two exact functions prove the edits together. The rules for conflicts, preferences and priorities are the compiler's
(global.c) and held in every table read; the depths belong to these functions. The point about long
branches is source reading and failed tries, not proof that no C does it.
