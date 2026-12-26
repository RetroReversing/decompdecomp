---
title: An actor's state machine repeats one animation step in four cases, two without the flag store in one arm
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 490-instruction N64 function, a jump table over 14 states. The searched best stood at 12050, full of gotos between
cases. Written once from the target with records for the actor and its data it was 4665, and 0 at the next compile that
parsed (the app's judge). The step that advances an animation is one block, written out in four cases; GCC's jump2 merges
the equal ends.

What the second compile changed, each undone alone from the exact source:

- 2300: two of the cases stored the "moved" flag before the step, and there the step's backwards arm does not store it
  again. The sign is a `jal; ..; j L; nop` where L stands just behind the `sw $zero` in the other copy. With the store in
  every copy the whole blocks merge.
- 900: two pad words read as record members. As plain `u16` globals their loads move above the member stores before them.
- 105: `state = 1;` before `ret = 1;`, so the target has the constant twice.
- 50: two float member comparisons inside `a && (b || c)`, operands the other way round.
- Not scored alone: the last state's arms, the move first and the removal in the `else`.

Controlled: decomp-repair `flag_store_repeat_dropped_in_first_arm` (#6645) makes 2300 -> 0 and
`inner_float_member_compare_mirror` 50 -> 0; the library already had 900 -> 0 (`scalar_global_array_view`) and 105 -> 0
(`constant_local_narrow`).
