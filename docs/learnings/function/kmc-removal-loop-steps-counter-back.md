---
title: A pruning loop: a for step on every pass and i-- where an element was removed (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 70-instruction N64 loop over an array of 16-byte records, `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`: it calls a
function that removes an element, or clears the element's pointer. Saved best 2595; 0 in the app's judge.

The sign in the target: `addiu $s0, $s0, -1` in the removing call's delay slot, then `addiu $v0, $s0, 1` in the slot of the
jump to the loop's end. It is not a counter stepped only where the element stays:

    for (i = 0; i < count; i++) {
        if (e[i].obj != NULL) {
            if (e[i].obj->state != 0xFFFF) { remove(e[i].id); i--; }
            else if (e[i].id == A || e[i].id == B) { remove(e[i].id); i--; }
            else { e[i].obj = NULL; }
        } else if (e[i].id == A || e[i].id == B) { remove(e[i].id); i--; }
        else { e[i].obj = NULL; }
    }

- The inner test appears twice in the target, once for each failed half of the `&&`. Written once, after
  `if (obj != NULL && obj->state != 0xFFFF)`: 2075.
- On the draft's byte offsets (`*(u16 *)((u8 *)&TABLE + i * 16)`) the right control flow gives 1315 with one `off` local and 3806
  without it; one record array gives 0, with or without locals for the pointer and the id.
- `i < (s16) count` for a `u16` count: 200.

decomp-repair `loop_step_in_one_arm_as_step_back`, then `operation_scope_depth`: 2595 -> 1315 -> 0. One function.
