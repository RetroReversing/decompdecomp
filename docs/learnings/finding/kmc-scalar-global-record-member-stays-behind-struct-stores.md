---
title: A global read as a record member stays behind the struct stores before it (KMC GCC 2.7.2)
kind: finding
compiler: KMC GCC 2.7.2 -O2 -g
evidence: verified
date: 2026-12-24
---

A display-list drawer, 569 instructions, `-G0 -mips3 -mgp32 -mfp32 -O2 -g`. After nine `Gfx` words written through a
struct pointer, the target loads a global pointer (`lw`, then its member) and two `f32` globals (`lwc1`, then
`div.d` and `trunc.w.d`). Declared as plain scalars, the loads and the divisions are scheduled ahead of the words: a
store to a struct member through a pointer cannot alias a plain scalar.

Source change: read them as members, which may alias the stores. `extern Point D;` / `D.x`, or without a new type
`((struct { f32 m; } *) &D)->m` and `((struct { __typeof__(D) p; } *) &D)->p->member`. `(&D)[0]->member` does nothing
on this compiler (it folds back to the scalar), unlike IDO. Judge results on the app's judge: pointer 1290 -> 30, the
two floats 5560 -> 0.

In the same function: a local set once from a float and stored only into bytes, `s16` instead of `s32`, swapped two
saved registers into place (30 -> 10), and `x = 0x400; if (!(c)) { x = e; }` written as `x = (c) ? 0x400 : (s32) (e);`
moved the join label ahead of the no-op after `mfc1` (10 -> 0).

Rules: `global_pointer_member_load_after_stores`, `scalar_global_read_as_record_member`, `byte_stored_local_s16`,
`default_then_computed_override_ternary`.
