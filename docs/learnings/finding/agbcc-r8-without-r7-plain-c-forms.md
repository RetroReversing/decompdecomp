---
title: agbcc: two plain C ways to a target that saves r8 but never r7 around a handle resolve
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

Four functions of one GBA game that resolve a u16 handle (`ldr`, `cmp`, `beq`, `ldrh`, `adds`), save `r4`-`r6` and `r8`,
and never touch `r7`; one also spills its last parameter (`str r1, [sp]`) while `r7`, `r9` and `r10` stay unused.
They had been given up as needing inline assembly (`agbcc-r8-without-r7-is-one-basic-block.md`). Which way
applies depends on one question: is the `r8` value already in `r8` while a resolve's branch runs?

The rule, from the compiler's source: `local-alloc.c` `find_free_reg` excludes the eliminable registers, `r7` among
them, so a value of one block gets `r4`, `r5`, `r6`, then `r8`. `global.c` `find_reg` tries the whole preferred class
(LO_REGS, `r7` included, in its second pass) before the alternate class, so under the stock flags a value that
crosses a branch does not get `r8` while `r7` is free.

## 1. The value goes to r8 only after the last resolve: stock flags

A 1290 state change, exact in the app under the stock flags. Right after the resolve's join, copy every value the
long block needs into a second local, then overwrite the originals with another live value:

    o = arg0; a = h; h = (u8 *)o; arg0 = (Ob *)a;      /* then use only o and a */

The overwrites are dead stores and `flow.c` deletes them, but while `cse.c` runs they stop it from putting the older
original back in place of the copy. Every value of the block is then local to it. Local scores (`fast_judge.py`):
plain typed source 1220, copies alone 280, one original overwritten 40, both 0. Overwriting with `0` is worse (cse
reuses the zero), and the order of the copies matters (parameter first). The winner also has the resolve's base read in
a `do { base = *anchor; } while (0);` and the never-true `if ((u16)(u32)h & 0x10000) h = 0;`.

## 2. The value is in r8 across a resolve: the reserved registers plus a re-derived source

Three functions, each with a profile for that function only, applied from an exact `compiler_experiments` trial:

- animation starter, three resolves: `-ffixed-r7`, 550 to 0;
- two-sprite spawner, three resolves: `-ffixed-r7`, 1365 to 0;
- sprite spawner with three position parameters: `-ffixed-r7 -ffixed-r9 -ffixed-r10`, 1340 to 0 (830 with the same
  source and only `r7` and `r9` reserved).

Earlier sweeps tried these flags and found nothing, because the flag is not enough alone: they judged saved sources and
small grids. What the source needed under the flag, with local scores:

- The staged `u32` resolve: `h = *slot; b = *anchor; if (h) { h = *(u16 *)h; if ((u16)h & 0x10000) h = 0; h += b; }`.
- **One variable for two short values that follow each other**: the resolve's base and then the member pointer
  (`p = *anchor; ... h += p; p = h->member;`), a global's address and then the next member pointer. 40 to 0.
- `f = p->flags; if ((u16)p & 0x10000) f = 0; f |= k;` keeps the byte load in its own register, so `orrs` works on the
  loaded byte and not on a copy of the mask. 1115 to 40.
- `if ((u16)param & 0x10000) other = 0;` before `param <<= 24; param >>= 24;` keeps the entry copy (`adds r4, r1, #0`
  then `lsls r4, r4, #0x18`): combine does not merge across the block boundary. 515 to 165.
- A parameter that ends on the stack: copy it (`z2 = z`), end the block with a dead test, use the original in a second
  dead test, narrow `z2` into a third local that lives across the call, and store `z = 0` at the end so that the original
  is set twice. The copy then conflicts with the original and leaves `r3`. 260 to 0 with that last store.
- `fence_solver.py` with `DD_EXTRA_FLAGS` set to the same flags for what is left (145 to 55, 55 to 20).

Failed experiments that would otherwise be repeated:

- Way 1 on the animation starter: 575 locally, against 550 saved. The address in `r8` is loaded before the second
  resolve, so the copy comes too late (it lands in `r3` or `r7` and is moved to `r8`).
- Making the `r8` value a plain copy source and destination only: its preferred class is still LO_REGS and it gets `r7`.

What is controlled evidence and what is one function:

Four exact functions of one game, one for way 1 and three for way 2. The allocator rules are read from the compiler's
source. A reserved register is a setting that makes the bytes come out; it is not evidence that the game was built with
it. That a value sits in `r8` across a resolve still fits an original whose resolve was one statement to the compiler.
