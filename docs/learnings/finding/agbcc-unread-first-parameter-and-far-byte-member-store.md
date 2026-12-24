---
title: agbcc unread first parameter and far byte member store
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: controlled
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

Nine leaf handlers of 6 or 9 Thumb instructions that read only `r1` (`ldr r0, [r1, #0x40]; ldrb; ...;
strb; ...; str r0, [r1, #0x40]; bx lr`): a sound library's track commands, each copying one command byte into a
field and stepping the stream pointer. Compiler `agbcc -mthumb-interwork -O2`. A field past offset 31 cannot be
addressed by `strb` directly, so the target has `ldrb r2, [r0]; adds r0, r1, #0; adds r0, #0x24; strb r2, [r0]` and
then loads `[r1, #0x40]` again.

The source change, and the measured result before and after (scores, the judge used):

- m2c drafts a lone `void *arg1` (sometimes with its uses as an unset `unset_r1`), so agbcc reads it from `r0`. The
  unread first parameter has to be there: `void f(void *arg0, T *arg1)`.
- The fields have to be members: `p->v = *p->cmd; p->cmd++;`, through a named struct or a cast to an anonymous one.
  Raw casts (`*(u8 *)((s8 *)p + 0x24) = **(u8 **)((s8 *)p + 0x40);`) compute the far field's address before the byte
  is loaded: 410.
- Judged by the app: saved bests of 425, 120 and 20 -> 0 on all nine.

Failed experiments that would otherwise be repeated:

- `u8 v = *p->cmd++; p->v = v;` is 420 for a far field.
- `old_agbcc -mthumb-interwork -O2` gave the same scores as `agbcc` on every variant tried (410, 120, and 0 for the
  member forms). These functions do not tell the two apart, so they are no evidence that this library's C was
  built with `old_agbcc`.

What is controlled evidence and what is one function:

The first parameter and the member spelling were undone one at a time on two of the nine (0x24 and 0x2D offsets).
One game, one family of nine near-identical functions.

The repair is the library rule `thumb_unread_first_parameter_command_byte` (decomp-repair #5535): on the m2c drafts
of all nine its one child judged 0.
