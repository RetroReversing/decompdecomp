---
title: KMC GCC 2.7.2 -O2: a viewport and projection set-up, where each global cursor's step stands among the packets
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

An N64 function of 144 instructions, `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2` (its own profile, no change). It fills
a viewport record behind a global pointer, sends a scissor, the viewport, a matrix, the perspective scale and a pipe
sync through a global display-list cursor. Saved best 2350, an m2c draft tuned by search. Typed from the target: 1250 at the first
compile, then 0 with two edits (`fast_judge`, the match confirmed by `compile_and_diff`):

- one local for the depth both default arms store: `z = 0x1FF;` before the `if` (`addiu $v1, $zero, 0x1ff` above the
  `beqz`, and both arms' tails shared): 1250 -> 210. A chained store changes nothing (1250).
- the matrix cursor's step after the next packet, `PKT(.., D - 0x80000000); PKT(.., cam->norm); D++;`: 210 -> 0. In the
  packet's argument (`D++`) or right after it 210, at the end of the function 150.

The rest is the SDK's macros: the scissor's fields as `(s32) ((f32) x * 4.0f) & 0xFFF` with the opcode as the FIRST
operand of the OR, and the viewport's cursor stepped inside its packet, `(u32) (vp++) - 0x80000000`.

From the saved best three edits are enough: the viewport step into its packet 2350 -> 725, the three last packets as
macros with the matrix step after the second 220, the opcode first 0. decomp-repair #6470 has them as rules
(`m2c_global_record_step_into_segment_packet`, `m2c_matrix_step_after_next_packet`,
`packet_opcode_local_last_operand_first`), which reproduce the three scores.
