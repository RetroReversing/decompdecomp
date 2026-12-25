---
title: IDO -O2, a loop over an object's parts whose vtable pointer sits in a saved register the C never gives it is C++ with inline setters (2130 -> 0)
kind: function
compiler: ido-7.1-ncc -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-25
families: [cpp_call_then_flag_inline_method, ido_halfword_store_const_unshared, ido_float_literal_mul_comma_rhs, cpp_subobject_array_method]
---

## Case

A 201-instruction N64 effect initialiser: one loop over 15 parts of 0x11C bytes, six float colours stepped and clamped, eight
`trunc.w.s; mfc1; sh` halfword stores, a matrix copy with a flag store after it, a position copied to a second array of 0xC bytes, and
a virtual call (`lh $t, 0x18($s1); lw $t9, 0x1C($s1); jalr $t9`) before the loop and in it. As C under `ido-7.1` its best stayed at 2130:
five stepped byte cursors, and saved registers one round off.

What named the front end: the vtable pointer is dead after each `jalr` and still has `$s1`. In C, no spelling tried put it there except an empty
`if (v) {}` after the loop.

## Source change and scores (exact judge, isolated; the app recorded 0)

1. Typed records with `part[15]` and `pos[15]` as members, one `for` counter, the floats declared in the order of their frame homes with the
   register-only locals after them, pool words as literals, still C: 970.
2. The same as C++: `arg0->v2(0.0f)` on a class with virtual methods, and inline methods for the colours, the matrix and the position: 380
   at the first compile.
3. The halfword member set to 1 is `u16`, not `s16`: 0.

Each piece written out again in the exact source:

- virtual calls through a `{delta, index, fn}` pointer local: 715;
- the matrix copy and its flag as two statements: 1255, with a pointer local 710;
- both colour setters as eight stores: 1350, where ncc folds `1.0f * 255.0f`; with `1.0f * (0, 255.0f)` 980. The first setter alone written
  out that way: 0. The second alone: 2075;
- the position as three locals and three stores: 0; without the locals: 500.

## Rule

IDO keeps one register for every signed store of a literal. `sh $fp` where the target has `addiu $t3, $zero, 1 .. sh $t3` and `sb $fp` means
that the halfword is unsigned; `= 1u` on a signed member changes nothing.

## Failed experiments

- C under `ido-7.1` from the typed form: `register` on the vtable local, the pointer cleared or stepped after the call, the vtable expression
  written twice, the matrix's element pointer used for the call (2925): `$v0` each time.
- The empty `if (v) {}` with the position copy on one source line: 620, and 1215 with the `u16` member. The `u16` only pays off in C++.
- The untyped best wrapped in `extern "C"` under ncc: 2157, with real virtual calls 2062. Typing comes first.

## Scope

One function. The scores of the pieces are controlled (one edit each on the exact source). Why an inline method keeps its `this` and its
constants apart is a hypothesis: IDO has no public source.
