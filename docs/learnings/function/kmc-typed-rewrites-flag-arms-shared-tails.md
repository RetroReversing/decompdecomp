---
title: which arm keeps a merged tail, and the shared pointer local that takes $a0, in six typed rewrites
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

Six functions of an N64 racing game, 170 to 284 instructions, saved bests 2480 to 3557 (machine drafts with byte offsets):
a trigger test, a least-used-node allocator, a sample loader, a voice allocator, an AI heading update, an orbiting camera.
Each was written once from the target with typed records instead of tuning the draft. No profile was changed.

The source change, and the measured result before and after (scores, `fast_judge.py`; the app recorded 0 for all six):

| function | saved best | typed rewrite, first compile | what was left |
|---|---|---|---|
| voice allocator (170) | 3175 | 9125 | the record pointer is a scalar extern of its own, not a member of the game record: 0 |
| AI heading (248) | 3161 | 160 | the flags word is a record member, so a store cannot move past its read into the branch slot: 0 |
| trigger test (284) | 2480 | 640 | `case` order 0, 3, 2, 1 and pads as array elements: 560; the flag's arms: 0 |
| camera (255) | 3557 | 11353 | `(s32)` before the `u16`, then statement order: 1462; both trig products in locals: 505; flag byte a record member: 0 |
| sample loader (182) | 3225 | 2195 | one shared `return err;` 2190; the error arms return themselves: 215; `s32` for the `u8` result: 10; `out = arg1;`: 0 |
| allocator (180) | 3025 | 3775 | below |

- Flag arms: the target presets 1, then `andi; sltiu $v0, $v0, 1; addu $a2, $v0, $zero`. `v = !(A) || !(B);` is 560,
  `v = 1; if (A) v = !(B);` is 850; `if (A && B) v = 0; else v = 1;` is 0.
- Which arm keeps a merged tail: jump.c's cross-jump visits jumps in order and merges only jumps to the same label. With one
  `return err;` at the end the early arm finds the last arm's copy and is redirected forward. With `return err;` in each error
  arm the later arms are redirected back into the first (`bnez $s2, <earlier free>`). The success paths must keep the
  shared return: `return err;` where `err` is known 0 becomes `addu $v0, $zero, $zero`.
- The allocator, in order: the common call after the walk and each `case` calling its own and `continue`ing (2380 -> 770);
  `break` on success (705); one pointer local for the next node and both freed pointers, with `prev = node;` where the
  list's head is read (270): the local then prefers `$a0`, so `prev` takes `$a1`; one `return p;` for both paths (75);
  the tail in both `else` arms instead of a label (0): both copies' references count before they are merged again, which
  puts the state's address above the call's result for `$s1`.

Failed experiments that would otherwise be repeated:

- A pointer local for the next node alone: 1395 from 705 (it takes `$v0`). Shared with the frees but with `prev = node;` still
  after the `switch`: 830; at the end of each case: 845.
- `goto` from the first case into the walk's frees: 1615, and it hides that the case has its own call.
- The phase step as `phase += 1`, through a temporary or as two plain statements: no change (75); as one chained expression: 205.
- `w * (h * 2)` for `lw h; sll 1; mult w, h2`: GCC doubles `w` instead (`h + h` and `h << 1` give the target's).

What is controlled evidence and what is one function:

Each step was judged alone on its function. The steps that `prove_chain.py` could not make are rules in decomp-repair #8189
(`negated_and_flag_as_arms`, `cleanup_arm_returns_its_error`, `list_walk_shared_pointer_local`,
`result_guard_before_dead_loop_shared_return`, `skipped_tail_label_into_else_arms`, `trig_products_before_member_sums`),
each checked on that one function. Which copy a cross-jump keeps is inferred from the results, not traced in jump.c.
Already covered: `entry_parameter_copy` (10 -> 0) and `unsized_extern_array` (160 -> 0).
