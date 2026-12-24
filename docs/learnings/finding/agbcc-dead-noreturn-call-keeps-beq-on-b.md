---
title: A dead call through a const volatile function type keeps an inner beq on the arm's lone b (Thumb)
kind: finding
compiler: old_agbcc -mthumb-interwork -O2 (GBA)
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

`old_agbcc -mthumb-interwork -O2`, no extra flags. A handle resolve is the then-arm of an `if` with an `else`, and the
target's inner `beq` lands on the arm's own lone `b`:
`cmp r2, #0; beq L; ldrh r2, [r2]; adds r2, r2, r0; L: b JOIN`. Ours goes straight to JOIN: one row, 10 points a site.
Earlier entries concluded that no plain C does this. That was wrong.

The source change, and the measured result before and after (scores, the judge used):

```c
typedef u32 DeadFn(void);
typedef const volatile DeadFn DeadEnd;      /* GNU C: const and does not return */

if (o->h) {
    ... if (p) { p = (T *)(u32)*(u16 *)p; ...; p = (T *)((u32)p + base); }
    if ((u16)base & 0x20000) ((DeadEnd *)0)();      /* last statement of the arm; never true */
} else
    p = 0;
```

19 functions of one game that were open at this row are matched in the app (byte-identical), 18 of them submitted by the
session that found the form: sixteen from 10, one from 20 (two sites), one from 40. The library rule
`thumb_resolve_dead_end_call_lone_branch` alone takes 13 of 16 of the saved near misses to 0.

Why it works (read in the source, and seen in the `.jump2` dump):

- `follow_jumps` (`jump.c`) looks through a jump only when `NEXT_INSN` of it is a BARRIER. `NEXT_INSN`, not the next
  real insn: one deleted-insn note between the two is enough to stop it.
- A call through a pointer takes both properties from the function type, so it is expanded as a libcall block (const)
  followed by a BARRIER (does not return). A function *declared* with both attributes is not const in this compiler: the
  call stays and nothing changes.
- The result is unused, so flow deletes the call in place and leaves notes. The branch round the call is the arm's jump
  to JOIN. combine proves the test false and makes that branch unconditional; it adds a BARRIER only when the next
  insn that is not a note is not one already, and the call's is there. What is left is `b JOIN; note...; BARRIER`.
- No instruction, relocation or symbol comes out, and the call can never run.

Placement:

- Which value is tested, and whether the call goes through `base` or `0`, rarely matters. `(u16)x & 0x20000` works;
  `(u32)(u16)x > 0xFFFF` is folded too early and does nothing.
- If the arm ends in a copy (`child = (T *)entry;`), the call goes after the copy.
- The test adds references, so registers can move. In two functions the score went to 55 and 95, and a search of
  `do { } while (0)` depths then gave 0.
- A resolve in a `static inline` helper that returns the value has to be opened in the caller first (200 -> 0).
- When several copies of the arm are cross-jumped into one, the dead call belongs in the copy that survives. End the
  others with `goto P;`, with `P:` just before the dead test, and test a variable that every path sets.

One arm's `movs rN, #0; b JOIN` that must become a jump to another arm's `movs rN, #0` (the last row of the function
that started at 40): jump.c sees `x = 0; goto L; L: if (x)` and sends the jump past the test before cross-jumping can
merge the two. It compares the register objects, not their numbers, so set another variable and copy it at the join:
`else { r = 0; goto Y; }` in one arm, `else { r = 0; } Y: t = r; Z: if (t ...)` in the other, with the then-arms jumping
to `Z`. When `r` and `t` get the same register the copy disappears. Two never-true arms were needed besides: one that
sets `r` to something else, so gcse does not turn the copy into `t = 0`, and one with two temporaries while `r` is
live, so `r` cannot take r0 (it had been `movs r0, #0; adds r2, r0, #0`).

Failed experiments that would otherwise be repeated:

- `__attribute__((const, noreturn))` on a declared function: no effect.
- `else { goto Z; }` into the other arm before its `t = 0`: the null test before it is cross-jumped away as well.
- `t = 0` in both arms with any number of dead arms: the jump past the test always comes first.

What is controlled evidence and what is one function:

The branch form is controlled (a ten-line case, and 19 functions). The two-variable join is one function. All of it is
one game and one compiler. These are scaffolds that show the bytes are reachable from C; they are not a guess at the
original source, which may well have used an inline assembly macro.
