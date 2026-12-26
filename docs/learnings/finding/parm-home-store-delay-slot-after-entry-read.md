---
title: A parameter's home store in the first branch's delay slot: a copy of the parameter before it lets sched1 move it
kind: finding
compiler: SN64 GCC 2.8.1 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

A 690-instruction scanf worker, `f(input, format, args)`. Its entry is `lbu s1,0(s3); addiu s3,s3,1; beqz s1,...;
sw a2,0x128(sp)`: the third parameter's home store in the branch's delay slot. Ours kept the `sw` before the `lbu` and
filled the slot with the `addiu`, the only difference left at 120.

The source change, and the measured result before and after (scores, the judge used):

120 -> 1 with two edits together (fast_judge), then 0 with the switch labels read from the ROM's tables (the app):

- `f(u8 *input, u8 *format0, ...) { u8 *format = format0; ...`: the second parameter copied into a local at the head.
- The entry read leaves its fence: `ch = *input++; do { ch = ch ? (n++, ch) : 0; } while (0);`, where the load was inside.

Why, from the sched1 and sched2 dumps and GCC 2.8.1's sched.c:

- reorg takes the last movable insn before the branch, so the `sw` must stand after the `addiu`. sched2 puts it there
  only when it follows the `lbu` in the RTL that sched1 leaves: the later store then has the `addiu`'s priority, and wins
  the tie. When the store comes first, the `lbu` truly depends on it (a QImode load may alias any store).
- Before reload, sched1 skips the leading run of parameter copies in block 0, but the run ends at the first insn that is
  not a copy from a hard register. combine folds `format = format0` into the parameter's own copy and leaves a deleted
  note in its place, so the run ends there and the next parameter's copy is scheduled with the rest of the block.
- A loop note is a barrier in sched1, so with the load inside the `do { } while (0)` the copy still cannot pass it.

So this needs a parameter *before* the stored one to be copied. Copying the stored parameter itself gives it another
stack slot.

Failed experiments that would otherwise be repeated:

- Either edit alone: 120. Copying the first parameter as well as the second: 120 (both notes then stand above the stored
  parameter's copy, sched1 skips notes at the head of the block, and that copy is again the leading run).
- The copy written after `charsRead = assigned = 0`: 165. The first parameter copied alone: 150.
- The entry read with no fence at all: 6185 (the allocation priorities change).
- `void ***const args`, `register` parameters, a local copy of `args` (3898), `(input++)[0]` for the read, reordering
  `charsRead = assigned = 0`: no change or worse.

What is controlled evidence and what is one function:

One function, matched. Undoing either edit gives the 120 back. decomp-repair rules
`reader_macro_load_above_fence_parameter_copy` and `reader_load_above_fence_parameter_copy` make both edits as one child.
