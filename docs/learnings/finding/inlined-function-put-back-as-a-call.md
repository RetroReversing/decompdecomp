---
title: a matched function inlined in another is put back as a static inline copy and a call, its arguments read from the target
kind: finding
compiler: gcc-2.7.2-kmc -O2, sn-n64-281 -O2
evidence: controlled
date: 2026-12-26
---

GCC leaves an inlined function's instructions as one run inside its caller, without entry and return and with other registers. Statements
written out in the caller never give the parameter's copy (`move $a3,$v0`) or the frame of a leaf that uses no stack (`addiu $sp,-8`): those
two together say "a call was here". `app/twin_inlined.py` looks for the run among the game's matched functions by the kinds of the
instructions (registers and offsets aside, a parameter's copy may stand between them), reads each argument where the matched function reads its
parameter, and writes the copy and the call over the lines of the saved C the run was compiled from.

- An argument set to a local for the call alone goes into the call: `g(a, bank + n * 7)` gives the copy to the parameter's register,
  `e = bank + n * 7; g(a, e);` does not (one function: 315 against 0).
- A local that goes on from a parameter nothing reads afterwards (`p = arg + 1;`) is that parameter: `arg += 1;` (815 to 590 there).
- That function went from 1305 to 275 by this alone, and to 0 with the merged rule `masked_shift_or_in_place_steps`.

Measured on the saved C of 427 open functions of eight N64 games: 24 have such a run whose lines are found. In 8 the call beats the fit
of the saved C (1846 to 585, 4405 to 2770, 3160 to 2655, 1005 to 275 ...); in the other 16 it does not and is not kept. Finding out that nothing is inlined takes 0.05 s.
Short matched functions (about 20 instructions) are found by chance in long ones and rarely help.

Wrappers that differ only in the function they call (a sine beside a cosine) are told apart by that call. A wrapper matched alone reads its
numbers by the name of where they lie in the game; every inlined copy has numbers of its own, so the copy must have them as literals. With
both a matrix builder went from 5850 to 505, its two inlined bodies byte-exact, and to 0 with the two element stores its saved C had wrong
corrected by hand. Its elements are stored through a stepped pointer: `*p++ = a; *p++ = b;` keeps an `addiu` after every store,
`p[0] = a; p[1] = b;` one base (4310 to 505 there).
