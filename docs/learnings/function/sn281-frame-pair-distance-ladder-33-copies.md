---
title: A 5695-instruction collision function is one distance-test macro used 33 times (SN 2.8.1)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

An N64 bowling game's test of two frame records against each other, `(s32 a, s32 b)`, 5695 instructions, frame 0xC0,
`$f20..$f30` saved. The saved best was m2c's draft with 200 float locals and `goto` tails: 241368 under the project's
`-mfp64`. The f64 argument passed as an `mfc1 $a3, $f24; mfc1 $a2, $f25` pair says `-mfp32`.
Between the calls to a small absolute-value function the target repeats one block: x difference, `c.lt.d` against a
limit, z difference, `len = max * 0.9264 + min * 0.3872`, `c.lt.d` again, y difference, the last term, `c.le.d`, two
scaled vectors, a call. There are 33 of these tests and only 22 `jal`s to the contact function: the rest `j` into
another arm's argument set-up.

The source change, and the measured result before and after (scores, the judge used):

Written once from the target and generated from a table of (b's point, a's point, constants). Isolated judge, `-mfp32`:

1. One macro per test in a `do { } while (0)` left with `break`, records and `Vec3d` locals, nested `len < K` guards,
   four `switch`es on a two-bit mask: 52671 at the first compile, frame and registers already right.
2. `case 0: break;` in the two switches that handle 1, 2 and 3 (the target tests `beq 1; slti 2; beq 2; beq 3`, so the tree
   roots at 1 of four cases), `da > 0.0 ? 1 : 0` for the mask's first bit, `if (len <= 4.5) { .. }` for `if (len > 4.5) break;`:
   44126.
3. Each output vector finished before the next (`na = d * s; na += P; na -= pos;` and then `nb`), and the three limit
   constants in the target's pool order: 60.
4. The limit chosen by an `else if` ladder on a local holding the state: 0
   (docs/learnings/finding/sn281-float-ladder-first-arm-hoisted-after-scheduling.md).

The app recorded 25541 for the exact source under `-mfp64`; its `-mfp32` trial was exact and was applied to this function only.

Failed experiments that would otherwise be repeated:

- An empty macro argument, or a macro that expands to nothing passed as one: the SN preprocessor writes a null character
  and cc1 stops with "parse error at null character". Use one macro per variant.

What is controlled evidence and what is one function:

One function. Taking the two empty cases out of the exact source gives 6335, and `switch_empty_case_below_first` puts both
back in one child (0). The constants are ratios of one radius per point (`r1 / (r1 + r2)`, `-r2 / (r1 + r2)`), which tells
which test a cross-jumped call belongs to.
