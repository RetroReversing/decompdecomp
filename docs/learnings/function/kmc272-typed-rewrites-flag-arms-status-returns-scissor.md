---
title: Four typed rewrites: flag set after two equal arms, returns in arms, unsigned scissor corners, indexed event ring (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

Four functions of one game, each written once from the target with typed records instead of tuning the saved best.

- **A nearest-so-far search over eight directions (143 instructions, 965 -> 0).** The target has `beqz $s7; slt; beqz $v0`
  with `addiu $s7, $zero, 1` in the second branch's slot. `if (!found || dist < best) { A } found = 1;` gives `sltiu; or`
  (460). Two arms with the same body and the flag after them are exact: `if (!found) { A } else if (dist < best) { A }
  found = 1;`. The flag set inside both arms scores 435. Three loads then three stores of 12 bytes are a record assignment.
  Rules: `staged_word_triple_record_copy`, `first_or_nearer_flag_arms`, then `same_value_store_chain`.
- **A collision test with the same tail in two arms (108 instructions, 811 -> 0 at the first compile).** `jal; nop; bnez $v0; li
  $v0, 1; move $v0, $zero` shared by every arm is `if (f(..) != 0) { return 1; }` in each and one `return 0;`. m2c's `v = 1; if
  (f(..) == 0) { v = 0; }` with `return v;` keeps the arms apart. Rule: `m2c_status_local_set_and_cleared_return_one` (115), then
  `explicit_loop_backedge` (0).
- **Aligned text inside a scissor (143 instructions, 4603 -> 605 at the first compile -> 0).** `cvt.d.w; bgez; ldc1; add.d; cvt.s.d` is an
  unsigned corner of `gDPSetScissor` (`y - font->height`, `height` a `u32`). Tests `beq 1; beqz; beq 2` are a `switch` on
  a `u32`; the same `switch` on an `s32` puts `slti $v0, $a3, 2` first (605). Rules: `parameter_split_copy_cleared_restore`,
  `m2c_scissor_corner_unsigned_inline`, then `ladder_trace_switch`, `gbi_raw_commands`, `gbi_command_byte_first`.
- **An eight-slot event ring (123 instructions, 2625 -> 0 at the first compile).** Five registers stepping by 0x14 from one symbol are
  loop.c's reduced member addresses: write `ring[i].member` in a `for`, a `switch` on the kind with full arms. A value
  tested in `$a0` and still there at a `jal` is that call's argument (without it 10), though the callee's own matched C takes
  none. The library stops at 1376 from the saved best; the cursor step is on the repair list (`typed_record_loops`).
