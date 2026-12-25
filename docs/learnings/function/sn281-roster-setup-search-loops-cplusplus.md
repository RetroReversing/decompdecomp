---
title: A round set-up in C++ (SN GCC 2.8.1): search loops whose found arm lies before the loop, head-break loops, an inline member test and the list class
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2
evidence: verified
date: 2026-12-25
---

A 278-instruction N64 function (SN GCC 2.8.1, `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`) that fills the
players of a round: a pick loop that retries used entries, a switch with two searches for a matching player, then the
inlined C++ list append of `sn281-inlined-list-code-is-cplusplus-write-the-class.md`. The saved best was m2c's draft at 9656.
Written as C++ from the target it was exact on the fourth compile, without scaffolding or a profile change.

What the target shows and what writes it (the app's judge, each row on the one before):

| source | score |
| --- | --- |
| C++, every loop a plain `for`, `p->active && m->group == p->group` in the test | 6486 |
| the test as an inline member function (`s32 r = 0; if (p->active != 0) r = group == p->group; return r;`), `for (i = 0; ; i++) { if (i >= n) break; .. }`, and a class method that no longer called an undefined symbol | 3385 |
| the three counted loops as `while (1) { if (i >= n) break; ..; i++; }` | 10 |
| `used = 0; j = 0;` in the target's order (`move $t0, $zero; move $a3, $t0`) | 0 |

- **A `slti; beqz` at the head with a `j` back to it** is `while (1)` with the step written last. A `for` with the break at its
  head is still rotated when its step is in the header (3385); the two search loops did not care.
- **A found arm that lies before the loop, at the start of the switch,** is an arm that ends in `break` inside the loop: GCC
  moved it out of the loop to an earlier barrier. m2c writes such a loop as `loop: if (i < n) { ..; if (f == 0) { i++; goto loop; }
  FOUND }`.
- **`move $a0, $zero`, then `xor; sltiu $a0, $v0, 1`, then a branch on it** is a flag: `r = 0; if (p->active != 0) r = group == p->group;
  if (r)`, written out or as an inlined predicate (both exact). The same test written with `&&` in the `if` scores 1630.
- **The compare's loads in the other order** come from a cursor stepped beside the counter (`(q++)->config`, 235) where the source
  has `T[j].config`.
- **The list class matched unchanged**, the third function it does so for (`push_back` of a node that is itself a global). The array of
  slot records in its place, still compiled as C++, scores 400.

C against C++: the same source with the append as an array of slot records and the predicate as a `static inline` function
is 830 when compiled as C. Two things stay: the address of the pick's table is formed three times in the loop instead of once
before it, and `&list.head` folds into the symbol where the method's `this` keeps `lui; addiu; addiu 8`. So a near-match whose
only rows are a table address not shared, in a game with inlined C++, is worth one compile as C++.

From the draft, decomp-repair #5613 and #5624 with the library's own `loop_else_break_all` go 9656 -> 8881 -> 8336 -> 7306 -> 5316 ->
4057 -> 4015 -> 3410 -> 2615 -> 2315 -> 1650 -> 900 -> 840, all still C; the order matters. **That last state is 0 once it is C++**: the
list class for the slot array, the unlink through the class's node type, everything else in `extern "C"`. On the way:

- The label another case jumps to has to go first (`case_arm_tail_goto_from_later_case_copy`): with it `loop_else_break_all` gained
  nothing (8176 -> 8176). A loop entered from outside is one GCC's loop pass leaves alone (the likely reason, not checked in the dumps).
- A lost `f(&G)` after a test of `G`'s member only helps with `G` declared as a record that has the member (2315 -> 1650; the
  argument alone 2770).
- The append written once after the `if` instead of in both arms: 1650 -> 900, though cross-jumping shares the code either way.

The table is one function's evidence. The C and C++ comparison is controlled only as far as the two sources say the same thing.
