---
title: agbcc literal address store escapes reused symbol register
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: observation
date: 2026-12-27
---

A 1261-instruction GBA state machine (catz `sub_08030C74`), `agbcc -mthumb-interwork -O2`. A big `switch` on a
`s16` global keeps the global's address in a saved register. In one arm, after a call, the target stores a constant
with a freshly loaded address (`ldr r1, =X; movs r0, #2; strh r0, [r1]`); ours reused the saved register and
cross-jumped into the other arms' shared `strh r0, [r6]`.

Source change: only that store written `*(__typeof__(D_X) *)0x0X = 2;` instead of `D_X = 2;`. Judge (the app's):
23755 -> 2325. Also on this function: two `s16` table reads passed to a call, `f(o, T[n * 2], T[n * 2 + 1], k)`,
named as `s16` locals first (the call is inside an `if`, so as a statement expression) set the load order:
860 -> 0.

Failed: `return` for `break`, `*(u16 *)&D_X`, `*(vs16 *)&D_X`, a local pointer and reordering the arm's blocks all
reused the register; writing every store of the global through the literal changed nothing.

Evidence: one function; the rules `thumb_one_scalar_store_through_address_literal` and
`thumb_condition_call_middle_arguments_halfword_locals` (decomp-repair #7758) make both edits.
