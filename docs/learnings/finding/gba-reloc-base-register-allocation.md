---
title: Why a handle resolve puts gRelocBase's value in r0 when the target has r3 or r7 (unsolved)
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: observation
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

GBA functions (`old_agbcc -mthumb-interwork -O2`) that turn a heap handle into a pointer with `base = gRelocBase;
if (h) h = *h + base;`, whose only differing registers are the base value's (and what follows from it). Read from the
`-da` dumps of the installed compiler and from a debug build of agbcc's `gcc/` (`make old`, same output):

- The load is in the block before the `beq` and the `adds` in the next, so the base is a *global* pseudo
  (`global.c`), not a `local-alloc` quantity. `thumb.h` has no `REG_ALLOC_ORDER`: `find_reg` takes the lowest free
  register. In the near misses the base conflicts with no register but the handle's and the long-lived ones, so it
  gets r0 (or the first register the handle leaves free).
- For r3 the base must also be kept out of r0 and r1: it has to be live where `local-alloc` has values in them, or be
  evicted by reload from each. For r7 (every lower register taken by the loop's values) it must be live across an
  instruction that holds a local value in r0, such as the `ldrb r0; orrs r0, r4` after the `adds`.
- So the target's base stays live past the `adds` as far as the allocator is concerned, although no instruction of
  the target reads it again. In the one matched function found with the base in r2, the base is read before the
  handle and used by two resolves.

The source change, and the measured result before and after (scores, the judge used):

Diagnostic compiles only, no score improved.

- A 119-instruction function (target base r3, ours r0): writing the later `*count = 0;` as
  `if (base) *count = 0; else *count = 0;` moves the base to r3, which confirms the liveness reading. It is not a
  match: the compare of the base stays and other reload registers change.
- An 80-instruction loop (saved 15): `if (i) o += b; else o = b + o;` (cross-jumped, no code of its own) gives the
  target's `ldrh r1, [r1]` in place, and every other row then follows from one choice, base r7 against r0 (the table
  pointer takes r7 where the target has it in r8). The app judge scores it 1880 because the length differs.

Failed experiments that would otherwise be repeated:

On the two functions above: dead `if (<bit test>) { <use of base> }` blocks after each statement (about 900
combinations), dead bits of the base ORed into byte and halfword stores, the base reused for the flags byte (with and
without `volatile`), `-O1`, `-fno-force-mem`, `-fno-gcse`, `-fforce-addr`, `-fno-expensive-optimizations`, and the
newer `agbcc` (which moves the handle instead). Identical arms round each `handle += base` (locals and parameters as the
condition) improved none of 16 near misses with this resolve (the run was cut short on the last of them). On the loop,
about 5,000 generated source forms (declaration scope and order, base type, how the slot and base are read, the store's
spelling, the base reused in the second loop) got within three instruction rows and none kept both the base in r7 and
the handle loaded in place.

What is controlled evidence and what is one function:

The allocator rules are read from the compiler's source and dumps and hold for any function. The two source changes
are each one function. Which C keeps the base live without leaving code is not known.
