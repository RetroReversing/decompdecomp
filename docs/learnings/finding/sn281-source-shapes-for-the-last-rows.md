---
title: source shapes that closed the last rows of large float functions (SN 2.8.1)
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32
evidence: observation
date: 2026-12-27
---

What the function (or case) looked like and the exact compiler and flags:
Functions of 50 to 613 instructions from one N64 racing game (vehicle physics, collision, effects), all under
`sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32`, each left with a few rows wrong.

The source change, and the measured result before and after (scores, the judge used):
- Loop tested at the top (`sltiu; beqz; ...; j`): `while (1) { if (i >= n) break; ...; i++; }`. `for` tests at the bottom.
- Two arms that compute with different registers and share `mov.s; swc1`: assign and store in each arm
  (`if (c) g = p->f = a / b; else g = p->f = d / b;`), 1535 -> 0 (library rule
  `chosen_float_stored_chained_in_each_arm`). A single store after the `if` lets the arms merge.
- `f0 = 0.0f` copied to a second register for a loop's stores: a chain in the loop, `v->x = v->y = v->z = 0.0f;`, not an
  inline that sets the vector (that gives `sw zero`).
- `r = p ? p->x : -1` that keeps `p` elsewhere: one variable, `r = p; if (r) r = r->x; else r = -1; return r;`.
- `if (x == 2) ... else ...` with `li 2` in the wrong delay slot: `switch (x) { case 2: ...; default: ...; }`.
- A field read again although it was just loaded: the store before it is written in the source, one statement per field.
- `lh; lw; addu; jalr` of a virtual call one slot off, with everything before it shifted: do the call in an inline that
  takes the object, `static __inline__ void get(Obj *o, V3 *f, V3 *u)`, 415 -> 0.
- A member's address that the target computes in the parameter's own saved register (`addiu $s0, $s0, 0x48`): an inline
  getter, `q = pos(p)` with `static __inline__ V3 *pos(u8 *b) { return (V3 *)(b + 0x48); }`, 1046 -> 0. The same sum
  written in place, or on a copy of the parameter, stays at 1046 (library rule `parameter_member_address_inline_getter`).

Failed experiments that would otherwise be repeated:
- For the shifted virtual call: 160 orders of the six statements before it and 300 field spellings, best 415.

What is controlled evidence and what is one function:
Each line is one or two functions, except the loop shape, which several needed.
