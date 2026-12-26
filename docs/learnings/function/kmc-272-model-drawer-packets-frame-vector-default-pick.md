---
title: Model drawer: a packet run published at the end, one frame vector, and a buffer picked twice from one base local
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 152-instruction N64 function advances a model's animation, clears two members of its position, flushes one of two
matrix buffers and writes 13 display-list packets through a cursor it loads from its first parameter and publishes at
the end. Its best was m2c's untuned draft (7342). Scores are the isolated judge's; the app recorded the last one.

Written once from the target with typed records:

- the buffer as `idx ? mtx[1] : mtx[0]` at both uses: 1448; as an inline `p = mtx[0]; if (idx) p = mtx[1]; return p;`: 773.
  The target computes `mtx[0]` once into a saved register (`addiu $s2, $s1, 0xc8`, then `addu $a0, $s2, $zero` and
  `addu $t1, $s2, $zero` in the two branch slots);
- `base = mtx[0];` as a local before the first use, both picks starting from it (`!idx ? base : mtx[1]`): 0. decomp-repair's
  `repeated_default_pick_shared_base` makes this edit from either form, but not through the inline helper;
- one local for the picked pointer, shared by both uses: 115 (an extra move of the base).

From m2c's draft, the steps that lead to 0:

- one block a packet on the one cursor, `{ s32 *pkt = cur; cur += 8; pkt[0] = A; pkt[1] = B; }`: 7342 -> 937. The pick of
  the third packet's second word stays between the packet's two stores, as the target tests after the first store;
- the zero stored to four floats held in a local (or as one chained store): 937 -> 513;
- m2c's `sp10`, `sp14`, `sp18` as one array passed to the callees: 2;
- the two frame zeros chained in the other order, `sp10[0] = sp10[2] = 0.0f`: 0.

The library had the last three (`float_zero_local`, `stack_run_array`, `call_chain_swap`). The first is decomp-repair's
rule `m2c_loaded_cursor_packet_arms`, which made no child here because m2c named the loaded cursor `var_s0` (the list is
written only inside an `if`), put the pick between two stores and wrote the last packet through a copy of the cursor named
after another register; it takes all three now. Without it a greedy chain of every family stopped at 5373 after 400
judged variants. The array alone, without the packets, gives 7107.

One function; the base local and the packet form are each shown by undoing them alone.
