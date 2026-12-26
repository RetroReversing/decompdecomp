---
title: A counter's step rises past later calls to an earlier call's arguments: write it at the end of its block (KMC GCC 2.7.2)
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 178-instruction N64 menu loop, saved best 335. The target steps a counter in a saved register among the arguments of the
third of eleven calls (`addiu $a2, $zero, 1; addiu $s0, $s0, 1; ..; jal draw`), and m2c wrote the step there; ours came four rows early.

The step belongs after that call. A call does not end a basic block for this compiler's scheduler, and a value that lives
across calls is no dependency of one, so the step rises over the calls after it. Tried at every place in the
block (the app's judge, with the change below made): each place above the `jal draw` 210, each of the thirteen places below it 0, so
the bytes do not say which; the end of the block is the likely source.

The other half of that function: a constant built in `$a3` before a call and stored from its delay slot
(`jal draw; sw $a3, 4($v1)`) is the packet's second word in the first free argument register, not a fourth argument. Dropped with its
prototype's parameter 335 -> 210; the step alone 275; both 0.

Rules: `m2c_packet_literal_trailing_argument_drop`, then `counter_step_past_calls_to_block_end` (decomp-repair #6655). The statement
slides that existed did not reach it from the 210.
