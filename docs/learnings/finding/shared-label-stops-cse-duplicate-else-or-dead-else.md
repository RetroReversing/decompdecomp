---
title: A label two branches use starts cse afresh: copy the else per branch, or give the if a dead else
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-26
---

SN GCC 2.8.1's cse carries what it knows past a branch only to a label that one branch uses. A label with two uses
starts with nothing known, so an address or a loaded pointer is computed again after it. Two N64 functions of one game
turned on this, in opposite directions; the running app gave both byte-identical.

**The target reuses a table address in the final else, the draft computes it again.** A 453-instruction menu page ended
an else-if chain with `else if (e->id == 7 && g == 2) { copy(t, A[i]); } else { copy(t, e->names[i]); }`, where `e`
stands for `T[index]` written out. Both tests branch to the one else, so the draft read `lui`/`addiu` for `T`, `lbu` and
`sll` for the index there again. Written as `if (e->id == 7) { if (g == 2) {..} else { copy(names) } } else { copy(names) }`
each copy's label has one use, cse keeps the address from the first test, and cross-jumping joins the two calls later:
1335 -> 0. What did not: a pointer local 755, an index local 885, a byte-offset local with a base local 690, `?:` 1545.
Sign in the target: both `bne` carry the same `lui` in their delay slots.

**The target reads the record pointer and its flags again after an `if`, the draft reuses them.** A 277-instruction damage
handler has `if (T[p->kind].threshold <= damage) { p->flags |= ..; }` followed by another test of `p->flags`. An else arm
that only stores something flow deletes (`else { damage = 0.0f; }`, `damage` not read again) keeps the end label out of
the path: 555 -> 0. `else { p->flags = p->flags; }` gives 0 too, so the bytes don't say what the original else was.

Library: `else_if_and_call_arms_nested`, `float_threshold_dead_clear_else` (decomp-repair #6760).

Two more spellings from the same session, each the last step of its function:
- A `sh $zero` in the delay slot of the second `bne` of what reads as `if (A && B)` runs whenever A holds: the clear stood
  between the tests, `if (A) { p->m = 0; if (B) {..} }` (1780 -> 0, `clear_between_and_tests_from_branch_slot`).
- `count += 4` at the end of a `for` body against `for (..; i++, count += 4)`: the two `addiu` and the two starting copies
  in the preheader change places (30 -> 0, `running_count_step_into_for_header`).
