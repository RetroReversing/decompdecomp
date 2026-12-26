---
title: Two failed guards around a menu whose arms share the guards' own action: the action comes first (KMC GCC 2.7.2)
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 381-instruction N64 inventory handler: two "pressed now, not before" tests that close the menu, then a chain of button
and stick tests, a five-element slide and a loop over the entries. The saved best scored 2795.

A typed rewrite from the target was exact at the first compile: a `PRESSED(b)` macro, one else-if chain with the sound
call written out in every arm, table entries by subscript (`entries[sel + 2].obj->x`), a `for` loop.

What the saved best had wrong, measured by putting one thing back at a time (standalone judge, each from 0):

- the arms' sound calls joined at one label with the sound in a local: 1250;
- the close action once, behind a `goto`: 205;
- the entry's address in a pointer local for the slide: 230 (the `addu` takes the table first);
- the entry loop as a guarded `goto` loop with a cursor: 228.

The largest step from the best itself is the control flow. GCC's cross-jumping keeps one copy of the close action, deep
inside the chain, and m2c reads the two tests as failed guards around everything, `if (!A || B) { if (!C || D) { X } else {
goto L; } } else { L: T }`. Written `if ((A && !B) || (C && !D)) { T } else { X }`, with a copy of T at each `goto`:
2795 -> 1455 in one step. The other new step is a global stored
inside the block entered on `if (G == 1)`: store `1`, not `G`. After a store through a pointer GCC loads G again, where the
target stores the register the test loaded (1455 -> 1215 here; 240 -> 0 as a last step).

From there existing families finish it, so the saved best reaches 0 by the library alone: `assignment_at_use` 725,
`call_into_each_arm` 260, `cursor_base_index_for` 48, `local_web_split` 8, `volatile_local_drop` 0.

decomp-repair rules `m2c_failed_guards_shared_tail_first_arm` and `compared_global_stored_as_its_literal`.
