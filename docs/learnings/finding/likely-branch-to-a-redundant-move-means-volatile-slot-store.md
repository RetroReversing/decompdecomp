---
title: A likely branch to a move that is already done has a volatile store in its slot (SN GCC 2.8.1)
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: observation
date: 2026-12-25
---

An N64 scheduler thread of 103 instructions: `for (;;) { osRecvMesg(&task.mq, &msg, 1); switch (msg->type) { ... } }`.
The target has `bne $v0, $v1, L54; move $a0, $s5` and, seven instructions later, `beql $v1, $zero, L50; sw $zero, 0x220C($s1)`,
where L50 is that same `move $a0, $s5` and L54 the instruction after it. Ours branched to L54 in both.

The cause is `reorg.c` (read in the public 2.8.1 source; SN's own build is assumed to agree). `relax_delay_slots` asks
`redundant_insn` whether the first instruction at a branch's target repeats one already executed, and if so moves the
target past it. The search back is given up when an instruction in the branch's own slot sets a resource, and
`resource_conflicts_p` says a *volatile* memory reference conflicts with everything. With no label between the
two branches and nothing there that writes `$a0` or `$s5`, a target that keeps the longer way round has a `volatile`
store in the slot.

The same field explained the other rows: its load stays below the store of a volatile counter, and its store stays above
the load of another.

Measured with the isolated judge:

| Source | Score |
|---|---|
| m2c's draft | 13205 |
| three rules (`goto_message_loop_switch`, `elapsed_u64_halves_scaled_quotient`, `symbol_minus_offset_record_member`) | 1330 |
| table read as a subscript, three counters `volatile` | 295 |
| the state field `volatile s32` as well | 0 |

Two matched functions wait on that field in an empty loop, so its declaration there is already `volatile s32`.

What does not replace it, with the field plain: `do { } while (0)` round the counter's step (165; it puts the load in
place but exchanges `$s2`, `$s3` and `$s4`), the quotient and the state store in one statement expression (150 with that), the fence round
either store of the second arm (310 to 1065), the counter stepped before the state store (no change). The `beql`
row stayed in each diff that was read.

The reading of `reorg.c` and the scores are one function; no small program was compiled for it.

The 0 was only measured in isolation. The app's record is the 295 source: this session was not allowed to add `volatile`
to a field that is not a hardware register.
