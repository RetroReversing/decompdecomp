---
title: KMC GCC 2.7.2: the last guards of a status chain nest round one shared return
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: controlled
date: 2026-12-29
---

A script opcode (224 instructions) ends with three calls guarded by one status local. The target has `bnez $s0, end` with
`addu $v0, $s0, $zero` in the slot of every guard, then `jal` for the last call whose result is returned as it is.

- `e = f(); if (e != 0) { return e; } e = g(); if (e != 0) { return e; } return h();`: 200, a `nop` in one guard's slot.
- only the last guard nested, `if (e == 0) { return h(); } return e;`: 300.
- the last two nested, `e = f(); if (e == 0) { e = g(); if (e == 0) { return h(); } } return e;`: 0.
- all nested with `e = h();` in place of `return h();`: two extra moves (`$v0` to `$s0` and back).

The library's rule `final_call_guards_nested_return` makes the 0 from the first form. In the same function a constant
assigned before a call (`err = 0; r = f(vm, v);`) had to be written after it for the target's slot
(`jal; addu $s0, $zero, $zero`).

Two more from the same session, same compiler:

- Two subscripts of one statement that share `row + k + 16` keep `addiu; addu; sll` only when `n = k + 16;` is a local set in
  the loop; grouping it with parentheses is folded into the scaled address (1848 -> 0, rule `repeated_offset_index_loop_local`).
- One byte loaded by a symbol and stored through a pointer just stored elsewhere is `strcpy(p, "");`: written as
  `*p = D[0];` or as a one-byte record copy it scores 420, as the string copy 0 (rule `empty_string_byte_strcpy`).

Each is one function. Why reorg fills all the slots is a hypothesis: one shared `return e;` leaves a single move to copy.
