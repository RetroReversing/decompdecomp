---
title: A global stored and loaded straight back, then loaded again past a store, is volatile; an array element reaches only part of it
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: observation
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

A 309-instruction N64 model loader, SN GCC 2.8.1 `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`. It stores a list number in a global and
fills seven record fields from seven tables indexed by that global. The target has `sw $v0, %lo(G)($a0); lw $v0, %lo(G)($a0)` back to back, one more
`lw` of `G` before each table read, and the last of them above the field store before it: `lw $v1, %lo(G)($a0); sw $v0, 0x28($a1)`.

The source change, and the measured result before and after (scores, the judge used):

`fast_judge.py`, the typed source with only `G`'s declaration, or the statement named, changed:

| how `G` is declared or used | score |
| --- | --- |
| `extern s32 G;` | 6760 |
| `extern s32 G[];` read and written as `G[0]`, or a one-member record | 390 |
| the array, and `G[0] = n;` written before the store through a pointer that preceded it | 270 |
| `extern volatile s32 G;` | 0 (not submitted: the project allows volatile on hardware registers only) |

The rule, read in the public 2.8.1 source (`cse.c` `note_mem_written`, `sched.c` `true_dependence`) and seen in the SN build's dumps:
- A store to a member through a pointer drops only in-structure references from cse. A scalar global is not one, so its value is reused. An array
  element or a record member is one, so it is loaded again after each such store. That gives the reloads, as in
  reloaded-global-read-as-array-element.md.
- The scheduler uses the same flag. The element's load depends on the field store before it and cannot rise above it; a scalar's load can. So a load
  that is both repeated after a store and scheduled above it is neither a plain scalar nor a plain element.
- cse forwards a value just stored unless an aliasing store comes between, and that store then stays between the two in the output too. So `sw; lw` of
  one global back to back is not an element either.
- Two volatile references depend on each other but not on a field store that is not volatile, and cse never remembers one: all three signs at once.

Failed experiments that would otherwise be repeated:

From the 390 form: the last read as `*G` or `*(s32 *) G` 390, through a `const` cast 330; the value stored from a local that is then set again 440; both
380. The store in a `do { } while (0)`: 855.

What is controlled evidence and what is one function:

The table is controlled, on one function. A matched function of the same file, which writes the same global and its neighbour, has both volatile: 0 with
it, 4590 without, 3075 with array elements. That the original declared it so is an inference from these.
