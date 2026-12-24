---
title: A cyclic index stepped down or up in two arms needs one shared s16 local
kind: function
compiler: KMC GCC 2.7.2 -O2 -g
evidence: verified
date: 2026-12-24
---

A 420-instruction N64 menu scroll handler, KMC GCC 2.7.2 `-G0 -mips3 -mgp32 -mfp32 -O2 -g` (its profile lacked `-g`). Two
`goto` loops step a 13-entry index down or up and repeat until the entry's flag bit is set. The target keeps both arms'
full code: `addiu` into `$a0`, `sll`/`sra`, `beqz` back to the loop top in one arm, `bnez` forward in the other, with
`move $v1, $a0` in the delay slot of the `j`.

The source change, and the measured result before and after (the app's judge): with an `s16 next;` declared in each
arm, `jump2` cross-jumped the up arm into the down arm (35 instructions missing, 4420), and no rewriting of the gotos
or of the flag test changed that. One `s16 next;` for the whole function gave 0: each arm's `next = index - 1` /
`index + 1` then uses `$a0`, the down arm's `index = next` stays after its branch, and the arms no longer match.

From the m2c draft (7250 with `-g`): one local for both arms' temporaries, `if (next >= 13) next = 0;` for
`t & -(t < 13)`, `next < 0` for `t & 0x8000`, float prototypes, the loop-back test inverted, then `G--` at the shared
countdown block (80 to 20) and `G++` inside the guard (20 to 0). decomp-repair `m2c_cyclic_step_arms_shared_index`,
`m2c_hoisted_decrement_shared_store`, `m2c_hoisted_guard_increment` (#5366).

Failed experiments that would otherwise be repeated: `while (1)` with `break` for the two loops (the loop optimizer
hoists the double constants and table address; 9070); per-arm locals with the gotos, found label and `index = next`
placement varied (all 4420).

What is controlled evidence and what is one function: all of it is one function; that the per-arm locals let the arms
cross-jump was measured by changing only the declaration.
