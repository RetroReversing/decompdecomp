---
title: A mission main loop whose frame is laid out by three inlined helpers (KMC GCC 2.7.2 -O2)
kind: function
compiler: KMC GCC 2.7.2 -O2 -G0 -mips3 -mgp32 -mfp32
evidence: verified
date: 2026-12-26
---

**What the function looked like.** 788 instructions with a 0x458-byte frame: setup calls, a text buffer, a loop that
builds a display list, and a chain that chooses the result. m2c's draft scored 14857 and drew one small byte array at
`0x18($sp)` that also held a display list pointer. Matched to 0 with the function's own compiler and flags; the isolated
judge and the app agree.

**The source changes** (each score is the finished source with that one edit undone):

- Two different objects at one frame offset are locals of `static inline` functions: GCC gives an inlined body's slots
  back after the call. The empty frame drawn twice before the loop is one helper called twice: 1133. A 3-byte number
  buffer in its own helper: 55. A 1024-byte `sprintf` buffer used inside the loop: 3000, because the address of a
  local of the function itself is kept in a saved register across the loop, and an inlined one is formed again
  (`addiu $a3, $sp, 0x28`) at each use.
- A guard's `||` written as a ternary: 3342 (finding: kmc-guard-or-folded-to-bitwise).
- `v = record->field; if (v == 0) v = K; G = v;` for two fog halfwords is an if/else with a store in each arm: 295 with
  m2c's two locals, 1100 as `?:`, which hoists the second read.
- Three colour bytes are read into three `u8` locals before any store: 645. Written as three direct copies, GCC reloads
  the bytes one at a time because the stores may alias.
- The result is an `s16` local: 105. As `s32`, cse reuses the register that already holds 1.

**What failed.** m2c wrote an 8-byte light as the string `"ddd\0ddd"`; it is data, so it needs the global's symbol. The
literal alone costs 910.

**Evidence.** One function, each edit controlled by undoing it. decomp-repair rules:
`address_taken_run_twice_static_inline`, `m2c_byte_buffer_pointer_run_twice_static_inline`,
`defaulted_guard_member_or_ternary`, `defaulted_halfword_read_store_per_arm` and
`global_colour_bytes_loaded_before_stores`.
