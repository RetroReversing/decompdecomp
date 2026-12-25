---
title: Plain C that needs dead stand-ins for its frame and `$f0` is a C++ function: inline methods under an EDG front end give them (IDO 5.3 back end)
kind: finding
compiler: mipspro-7.2.1-ido5.3-ncc -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: controlled
date: 2026-12-25
---

The case: `func_802FB1C8` (579 instructions, aero-fighters-assaul), a selection menu with a jump table, a six-element loop and
`!unlocked[0] && unlocked[1] && prev == 3` tests in a `u8` switch. Both sources below are 0 in the isolated judge (`fast_judge.py`).

**As C++** (`mipspro-7.2.1-ido5.3-ncc`) it is ordinary code. Three signs were inline methods:

- a value worked out, clamped and thrown away (`div.s`, `c.lt.s`, `bc1f` with an empty arm) is an inline getter whose result is unused:
  `inline f32 prog(Menu *m) { f32 t = m->timer / 0.25f; if (t > 1.0f) { t = 1.0f; } return t; }`, called as `prog(self);`;
- a member pointer copied to another register before its offset is added is `getGame(self) + K`;
- a `beql` whose slot is a `nop`, and not the next instruction hoisted, held a test that folded away late. Here `(i * 0) == 0` twice stands in
  for it. What the original wrote there is unknown.

**As plain C** (`ido-5.3`) the same bytes need stand-ins for each: `(self->state * 0) == 0` twice, a dead clamp in two states, one word local
reused for a pointer, and `!(x != 0)` written twice in one test. Eight simplifications tried one at a time each scored worse, by 10 to 1010.

Why the doubled test matters, from uopt's own listing (`-Wo,-zdbug:5` and `-zdbug:6`):

- a spilled **variable** goes to its own home; a spilled **expression** (`!(x != 0)`, a conversion, a member read) gets a temporary below all
  the locals, in value order;
- `cfe` gives `!(cmp)` used as a value a temporary slot, and a second one to the first statement after a `switch` header. When every test uses
  the same slot they are one variable; when they use different slots the common value is an expression, live across the blocks, and takes a
  word of its own. That word is what moves the next variable's home;
- so a home one word off, with the frame's size right, can mean that a repeated condition should be an expression range and not a
  variable. Don't pad the frame: change how the repeated condition is written.

One more read of `self->timer` in a clamp (`else if (self->timer < 0.0f)`) raised that value's priority enough to take `$f0`.

What to do: when a C match needs dead code to place a spill, try the EDG front ends (`ido-5.3-ncc`; `mipspro-7.2.1-ido5.3-ncc` when there is a
jump table of four or five cases) with the plain source before searching for more stand-ins.

From m2c's untouched draft under `ido-5.3`: 25949 -> 14283 with shipped rules, then 2384 with the rules of decomp-repair PR #6048. The rest was
by hand.

One function. The home and temporary order was read from listings of variants of this function only.
