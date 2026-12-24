---
title: SN GCC 2.8.1, a list head read as an array element orders the insert's arguments after the field stores
kind: function
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: observation
date: 2026-12-24
---

A 59-instruction N64 menu initialiser: a loop over an item table that keeps the widest text, then writes to the
object's width and height, then an inserting call that takes the object and `&head`, with the head's value read from a
global. Near miss: the `& ~3` mask sits in `$a2` where the target has `$a1`, `addiu $a1, $sp, K` is at the block's head
(the target has it after the global's load), and the last field store sits below the global's `lui`/`lw`.

The source change that decided it, from 305 to 0 with the app's judge: `extern void *head;` read as `head` became
`extern void *head[];` read as `head[0]`. Found by the existing family `unsized_extern_array`.

Before that, from the m2c draft at 500:
- the draft's `goto` loop with a pointer local for the font table became
  `for (;;) { text = items[count]; if (text != 0) { ...; count++; continue; } break; }` with the table passed directly
  (515; a plain `for` or `while` rotates the loop and scores about 3500);
- the maximum became `{ s32 x = self->width; if (x < w) x = w; self->width = x; }` (305).

Hypothesis, not checked in a dump: the array element is a member reference (`MEM_IN_STRUCT_P`), so sched1 must assume
it can alias the stores through the object pointer; the load then depends on them, and the argument set up in `$a1`
moves below the field stores, which frees `$a1` for the mask.

Failed experiments that would otherwise be repeated: a second name for the object (`m = self;` before and after the
loop, later uses through it) plus an empty `do { } while (0);` before the call is also exact, but it is scaffolding for
the same scheduling and is not needed. An empty one-shot loop alone (280), inline helpers around the insert (305),
other profiles (KMC 2.7.2 844, SN 2.7.2 585 and worse) and `-fno-schedule-insns` (860) did not do it.

A shorter path, found afterwards from the same m2c draft and keeping its untyped form: write the table address directly
at the call (no pointer local; decomp-repair rule `pointer_local_initialised_array_argument`, 500 to 489), then the
`goto` loop as `for (;;)` with `continue`/`break` (family `loop_else_break`, 489 to 0). No change to the head global or
the maximum is needed there: the array-element step above was only needed by the typed rewrite (`void *` head).

One function; the steps and scores are measured, the explanation is not.
