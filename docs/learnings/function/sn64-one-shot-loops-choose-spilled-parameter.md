---
title: Which of two parameters is spilled, chosen by two one-shot loops round a flag test (SN GCC 2.8.1, 5143 -> 1045)
kind: function
compiler: SN GCC 2.8.1 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-26
---

An N64 object constructor of 450 instructions takes a `u8 type` and a `u32 flags`, both live over about twenty calls. The
target keeps `flags` in `$fp` and spills `type` as a byte (`sb $a2, 0x28($sp)`, `lbu` for each use); ours did the reverse.
It also has a `move $s0, $zero` just before `$s0` is set from `flags >> 20`.

Two edits around that test, needed together:

- `mask = (flags | arg5) >> 20;` where `arg5` is a `u8` just set to 0. The operand is always zero after the shift, and the
  clear of its register is what survives. Alone: 5143.
- The test and its body inside `do { do { .. } while (0); } while (0);`: 5143 -> 1045. References inside a loop count more
  in global allocation, so `flags` goes ahead of `type`. One loop gives 4873, and two loops without the or-ed operand
  leave 705 on the finished source.

The rest was source order and const tables (sn64-const-table-read-through-pointer), then 0 in the app's byte judge. Both
edits are scaffolding: they change nothing the program does, and the original more likely had a macro there. Tried without
effect on the spill: `flags & 0x7FF00000` before the shift, a separate `u8` local for the parameter, xor and masked forms.
