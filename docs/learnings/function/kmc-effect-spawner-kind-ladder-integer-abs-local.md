---
title: "An effect spawner of twenty nine-argument calls: tests of a kind and a mode as one truth value, an integer distance in a local before its float product (KMC GCC 2.7.2)"
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

An 1842-instruction N64 function that starts smoke, sparks and debris for an object: a ladder on the object's kind and on an effect
number, twenty calls of one nine-parameter sprite spawner, five short loops. The saved best (103736) was m2c's untouched draft, whose
twenty calls had kept four or six arguments. Written once from the target with the records and prototypes of the matched callees, it was
11790 at the first compile and exact at the second.

The two edits between them (the app's judge; each undone alone on the matched source):

1. `if (p->kind == 1 && n == -2)`, not `isBox & (n == -2)` with `isBox = p->kind == 1;` as m2c's draft has it. The target computes both truth
   values and one `and` (`xori; sltiu` once for the kind, then `xor; sltiu; and; beqz` a test; `n >= 0` is `nor; srl 31`). A bare flag beside
   `&` gives two branches and an `andi $v0, $v1, 1`: 3020. `isBox && ..`, `(isBox != 0) & ..` and `(p->kind == 1) & ..` are all 0.
2. `d = ABS(pos.x - box->x); pos.x = pos.x + v.x * d;` with `s32 d` and `ABS(x)` as `((x) < 0 ? -(x) : (x))`, not the macro inside the product.
   Inside, GCC converts to float and multiplies in each arm of the conditional; the target picks the integer (`subu; bltzl; subu`)
   and has one `cvt.s.w` after the join. Five sites, 8470.

What was right at once, from the target alone:

- `TV(30, 25)`, a macro `(G ? (a) : (b))` on the TV standard, for every pick, straight in the arguments. The first pick of a call comes
  out as `beqz; j`, the second as `bnez` over one `li`: the same source.
- `TV(i * 30, i * 25)` to an `s16` parameter: two saved registers stepped by `0x1E0000` and `0x190000` with a `sra 16` in each arm.
  The callee's own C has `u16` there, which would be `andi`.
- The parameter set again (`arg2 = 100;`) after the first loop, where the target reuses its saved register for a `li 100`.
- `(f32) (s16) (arg2 / 50)` beside `arg2 / 10` in a loop: the first is held sign-extended, the second as its `sll 16`.
- `return;` in every early arm; arms that end alike share their last call by cross-jumping, written out in full in each.

Controlled: both edits had no family (3020 -> 2110 and 8470 -> 8065 in three steps through other shapes); decomp-repair #7515's rules
`flag_local_and_plain_compare_truth_values` and `integer_abs_factor_through_local` take each to 0. From the draft,
`m2c_lost_stack_arguments_of_two_picks` writes twelve of the twenty calls back, 103736 -> 68431, then 66003 with the first rule and 63405 with
`unprototyped_float_call_prototype`; the rest waits on `lost_call_arguments` reading a stack word that two ways in set. A search from there also
takes `extern_volatile_global` on the TV global (61603): a wrong turn, the match has no `volatile`. One function.
