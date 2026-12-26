---
title: IDO -O1 reloads one stored float although the source is right: the function before it in the file decides
kind: finding
compiler: ido-5.3 / ido-7.1 -g3 -O1 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: controlled
date: 2026-12-26
families: matched_predecessor_context
---

What the function (or case) looked like and the exact compiler and flags:

The 79-instruction distance check that `ido-o1-load-index-heavy-member-and-uncached-float.md` left unsolved at 235:
`dx = a->x - b->x; dz = a->z - b->z; dist = sqrt(dx * dx + dz * dz); ...`. The target reloads `dx` from its stack home
(`lwc1 $f6, 0x1c($sp)`) and squares `dz` first, while `a`, `b` and `dz` stay in registers. Its twin in the same file is
the same source and keeps `dx` in a register. About 100 spellings by several agents all kept `dx` cached.

The source change, and the measured result before and after (scores, the judge used):

None in the function. The twin's plain source scores 355 compiled alone and **0** with the function that stands before
it in the ROM, already matched, in front of it in the same source (`fast_judge.py`; also 0 with the two or three
functions before), and the app saved that source and profile as the match. The earlier best goes 235 -> 40 with the
predecessor alone; `commute_factor` (20) and `relational_operand_mirror` (0) then finish it (`prove_chain.py`). ugen keeps something from one function to the next: after some functions, the first float a
function stores to a local is not reused from its register, and the later read loads it again.

Which functions leave ugen like that (IDO's own `cc -S`, the same second function behind each):

- `T f(..) { T y; switch (x) { default: y = 99; break; } return y; }`: the next function reloads. So does the same with
  1 to 59 cases, a parameter in place of the local, `s16` parameters, `u8` for both the local and the result.
- Not: the same without the last `break;`, with a `u8` local returned as `s32` (a conversion), a `switch` without
  `default:`, a `void` function; nor `if`, `if`/`else`, `while`, `do`, a label or `goto` before the `return`, straight
  code of 0 to 59 statements, calls, 0 to 59 empty functions.
- ido-5.3 and ido-7.1 agree on the first two. The one `s32` counterpart tried (differences passed to a call) did not
  change.

How to tell: one extra `lwc1 K($sp)` (or a missing one) of a local the same block has just stored, everything else
following from it, and a matched twin with the same source that does not have it. Compile it behind its real
predecessor before trying any spelling (`app/predecessor_units.py`, `float_reload`, offers the nearest one to three to
the Deep Permuter). Send the unit with `suggest(function, compiler, flags, source)`.

Failed experiments that would otherwise be repeated:

- In the function: 5,376 combinations of nested assignments, comma forms, empty tests and blocks never reload `dx`
  alone with the target's instructions. Of 26,908 of pointer types, member forms and local records 475 seemed to, and
  each did so only because of the generated function compiled in front of it: a search that compiles many candidates
  in one file has to compile a hit again on its own.
- A label between the two statements gives the right call code but reloads `a` and `b` (330). A store to `a` between
  them (`a += t * 0`) is right but for its own `sw` (200): a store to a variable drops every cached value computed
  from it.
- `extern` declarations (0 to 39) or trivial functions in front change nothing, nor does the twin in front.

What is controlled evidence and what is one function:

The predecessor shapes are controlled (small programs, one change at a time). That the file's real predecessor makes the
target exact is one function. What ugen carries over is not known (IDO has no source here).
