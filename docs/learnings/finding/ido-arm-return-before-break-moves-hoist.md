---
title: IDO 5.3 -O2, a switch arm's own return before the shared return moves as1's hoist far above the switch
kind: finding
compiler: ido-5.3-tables4 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

Two sibling N64 functions of `aero-fighters-assaul` (`func_80319AA8`, 246 instructions, and `func_80319E80`, 283): a loop over
wingmen, a loop over enemies inside it, and a four-case `switch` in that. Both are exact and matched.

- **An arm's own `return 1;` when `return 1;` follows the switch.** `case N: if (C) { ..; return 1; } break;` against
  `case N: if (C) { .. } break;`: the instructions are the same, but with the inner returns the zero of the outer loop's
  offset moves above the load of its bound (`move $s3, $zero; lbu; blez`), where the target has it in the branch's delay slot
  (`lbu; blez; move $s3, $zero`), far above the switch. Dropping three such returns: 65 -> 5. Look for a source cause *below*
  a hoist that is out of place, not only beside it.
- **A call's result compared with a member kept in a local.** `f(x) != (v = p->m)` gives `beq $v1, $v0`; both set first,
  `(r = f(x), v = p->m, r != v)`, gives `beq $v0, $v1`. 5 -> 0 in each function.
- **One word local for two values.** The target has a loop count and a state (`func_80319AA8`), or a state and then a pointer
  (`func_80319E80`), in `$v1`. A separate local for the second takes `$v0`; one `s32` for both conflicts with a call's result
  and takes `$v1`. In `func_80319E80` a dead `if (r) {}` hid this: removing it gave 35, and the shared local 0 without it.

The rules are in decomp-repair #6162: `ido_case_arm_return_before_break_dropped`, `ido_call_compare_operands_staged`,
`m2c_byte_count_into_temp_of_its_register` and `m2c_element_read_and_flag_ladder_one_word`. With that pull request's others
the untouched m2c drafts of all four functions with a four-entry table reach 0. For `func_802DF5EC` the last part (71 -> 0) is
seven rules in a fixed order, each fixing a word or two of the frame, which the search does not find by itself.
