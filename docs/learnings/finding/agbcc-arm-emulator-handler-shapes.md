---
title: agbcc_arm CPU-emulator opcode handlers: high byte first, a second u16 local, inline fetch and push
kind: finding
compiler: agbcc_arm -mthumb-interwork -O2
evidence: controlled
date: 2026-12-30
---

What the function (or case) looked like and the exact compiler and flags: about 50 ARM opcode handlers of an
emulated processor in one GBA ROM, each taking the CPU record as a `u8 *`, compiled with
`agbcc_arm -mthumb-interwork -O2`. Scores are the app judge's.

The source change, and the measured result before and after (scores, the judge used):

- A little-endian operand read as `lo = buf[pos]; hi = buf[pos + 1];` keeps the record pointer in `ip` and stores the
  stepped position after the sign conversion. Read `hi` first and it goes to `lr`, `hi` to `ip`, and the store comes
  before the conversion: 310 -> 0 (six conditional branches). Rule `arm_byte_pair_high_byte_read_first`.
- Call handlers: an `inline` fetch16 returning `s16`, an `inline` push16 taking the pc by value, and an early
  `return` on the flag: 505 -> 0. The push address as `*(u16 *)(sp + (u32)mem - 2)` sets the `add` operand order.
- Increment and decrement handlers: the flag byte read first into a local, `d = old + 1;` in a `u32`, then `v = d;` in
  a `u16`: 460 -> 0.
- A compare handler (no result stored): `d = a - b; e = d;` and use `e` for the flags (305 -> 0).
- A rotate right through carry: modify the operand local in place (`a &= 0xFF; a >>= 1; if (f & 1) a |= 0x80;`) after
  the flags local: 100 -> 0.

Failed experiments that would otherwise be repeated: pointer casts, struct records and inline helpers do not change
the branch handlers' registers without the byte order. A dispatch loop (`table[mem[pc++]](cpu)` four times, each
guarded by a halt test) stays at 85 with registers only, across spellings, `do {} while (0)` fences and statement
orders. A rotate left through carry stays at 250.

What is controlled evidence and what is one function: the byte order held for every branch handler; the other shapes
were each checked on two or more sibling functions except the compare and rotate ones (one function each).
