---
title: "An inventory drawer from its file's records: a wrap-around neighbour stored in each arm, else arm first, and an elapsed-time test as a u8 helper (KMC GCC 2.7.2)"
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 982-instruction N64 inventory screen: input, two lists rebuilt from a slot table, the previous, current and next entry
of each list, two loops that draw up to three icons with a count, and a fading icon. The saved best (23004) was m2c's
untouched draft. Written once from the target with the slot record, prototypes and list-building helper of the matched
functions beside it, it was 5146 at the first compile and exact five edits later.

Edits, each on top of the last (the app's judge):

1. The text buffer 16 bytes smaller, `char buf[4]` (8 is exact too; 12 and more leave the frame too large): m2c sizes it to the
   whole hole in the frame, but in a function with loops part of that hole is stale slots nothing reads. A table member
   read in place after a run of stores (`if (T[G].kind == 0x19)`), not into a `u16` local (that keeps an `andi`: 100). An
   elapsed-time test as a `static inline u8` helper whose two arms each end `if (over) { return 1; } return 0;`
   -> 2990.
2. The three neighbours of each list as separate globals -> 1985. Not needed in the end: arrays of three match as well.
3. `prev = (i != 0) ? list[i - 1] : list[n - 1];` as an `if`/`else` that stores to the global in each arm. The store
   ends the arm's block, so the next statement's loads can't be scheduled above it; cross-jumping merges the two stores.
   -> 400.
4. Two rows left, `bnel $v1, $zero` where ours had `bnez` with the same delay slot: the arms the other way round,
   `if (i == 0) { last } else { list[i - 1] }`. The branch then takes its slot from the arm it jumps to. -> 0.

The elapsed-time test (`t / 60` or `t / 50` as a global says, against a limit):

- `return x >= n;` in each arm of the helper: 1100, the limit is a constant after inlining and becomes `slti; xori`.
- The same test in the caller, as m2c drafts it or with both arms `f = 1; else f = 0;`, with a `u8` or an `s32` flag: 1100;
  the target's `andi 0xFF` before the test is lost. A helper returning `s32` with `& 0xFF` at the call: 1100.
- `static inline u8` with the time as a parameter, or read inside: 0. One arm drafted the other way round
  (`if (x < 5) return 0; return 1;`): 320.

Both `(id != 0x19) & (id != 0x26)` and plain `&&` chains on a local give the target's non-short-circuit pairs.

Controlled: put back one at a time on the matched source, the library's `branch_orientation`, `inverted_clamp_store_arms`,
`override_store_split`, `call_negative_byte_literal_unsigned`, `single_use_inline`, `duplicate_tail_call_into_if_else_arms`
and `loop_counter_block_scope` close their edit alone. Two had no family: decomp-repair rules
`two_arm_limit_flag_u8_inline_predicate` (1100 -> 0) and `call_buffer_two_loop_slots_trim` (16 -> 0). One function.
