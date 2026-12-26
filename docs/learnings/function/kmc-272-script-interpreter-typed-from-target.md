---
title: A 2976-instruction event-script interpreter written from the target, and its last steps (member reads, a pointer local set above a call)
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

An N64 event-script interpreter: `while (!done) { switch (p[0]) { .. } } return result;`, 156 opcodes through one jump table,
the script cursor `p` in `$s3`, the project's own profile. The saved best was m2c's draft at 104207. It was not tuned.

The source change, and the measured result before and after (scores, the app's judge):

Map the jump table first (`read_data`, opcode -> address), then write every case typed from the target, the cases in the
order of their bodies. Scores in order: 45250, 44335, 43545, 40690, 36959, 5445, 1945, 1140, 775, 135, 0. What moved it:

- Script operands read as record members, `((struct { s16 v; } *) (p + K))->v`, not `*(s16 *) (p + K)`: 45250 -> 44335.
- An object pointer or list cursor declared inside each case that uses it. One function-wide `o` crosses calls
  somewhere, takes a saved register and shifts all the others.
- `if (obj != NULL && state != NULL)` written out in every case. loop.c hoists the test pair into one register by itself;
  an explicit `both` local changed the order of the hoisted instructions.
- A flag that is set to 1 beside `done = 1` is set BEFORE it. After it, GCC reuses `done` as the constant 1, which gives
  `done` more references, and the priority between `done` and the hoisted test pair (`$fp`) turns round.
  In the matched source, the two such sites written flag first are 28565, one of them alone 28560: fix every site at once. Rule
  `local_flag_set_after_equal_constant_stores`.
- 36959 -> 5445: the arms' order, the frame records at the level of their case's block, `s32` index and mask locals.
- `G = x; F = y;` in a different order from the listing's in two cases, found by trying the permutations.
- A run of seven halfword operands stored to scalar globals: one operand read plainly, `*(s16 *) (p + 0xC)`, the other six as
  members, in ascending operand order (1140 -> 775). A plain load waits for the stores to scalar globals before it; the
  member loads rise above them. The target's one late `lh` names the plain read.
- `playerObj->rot.y = angles.y; angles.x = pos.x; ..` where the target loads `playerObj` again afterwards and keeps the later
  float loads below: the pointer of that one store is read as a record's member, `((struct { Obj *v; } *) &playerObj)->v->rot.y`
  (775 -> 135). All uses in the case read that way: 905; all but the last call's: 640; as an array element: 775. decomp-repair rule
  `global_pointer_store_base_member_read`.
- `$s0` set with `addiu $s0, $s3, 8` a few instructions AFTER a `jal`, though nothing calls again: the statement stood ABOVE the call.
  `q = (u16 *) (p + 8); angle = -f(..);` is 0, `angle = -f(..); q = ..;` 420 (`$a2`), a function-wide pointer shared with another case 75.
  Crossing the call earns the saved register; sched2 then lowers the `addiu` past the call. Rule `pointer_sum_local_above_call`.

Failed experiments that would otherwise be repeated:

- For the `playerObj` reload: `do { } while (0)` round the first conversion (715; round everything after it 350), the store through an `s32 *`
  local, an own `Obj *` local, output pointers, every order of the four statements (641 at best).
- For `$s0`: every place of the assignment below the call, with one, two or no locals for the angle (75 to 135).

What is controlled evidence and what is one function:

One function. The three rules give their child on this function from the C before each fix, and the judge scored those children
as the pull request says. The scheduler and cse reasons are read from GCC 2.7.2's public source, not from KMC's.
