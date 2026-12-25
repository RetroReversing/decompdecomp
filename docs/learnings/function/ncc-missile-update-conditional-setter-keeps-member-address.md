---
title: A missile update blocked by a four-case jump table is C++ (MIPSpro 7.2.1 front end, IDO 5.3 back end); a conditional inline setter keeps a member's address in a register
kind: function
compiler: mipspro-7.2.1-ido5.3-ncc -O2 -mips2 -G 0 -non_shared
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 696-instruction N64 `u8 update(self, now, dt)` (10518 saved after 79 attempts of m2c's draft under `ido-7.1`): two virtual calls through a
sub-object's vtable, eleven 4x4 matrices in the frame, and `sltiu $at, $t7, 4` before a four-entry jump table. Its notes called it blocked on
`ido-5.3-tables4`. The signs of C++ beside the table:

- virtual calls with the vtable in `$v1` (`lw $v1, 0x158($a0); lh $t7, 0x10($v1); lw $t9, 0x14($v1); addu; jalr`), where C gives `$v0`;
- `a == 5 && f() && b != 7` computed as a value in `$v1` (`xori; sltiu; beqz; ... sltu $v1, $zero, $v0`);
- one member store through its record's address, `addiu $v0, $s0, 0x1C0; sb $t0, 0xAC($v0); sw $v0, 0x34($sp)`, while every direct store folds
  the two offsets (`sb $t0, 0x26C($s0)`), and later calls reload that address from the frame.

The source change, and the measured result before and after (scores, the judge used):

The function written from the target with records and block-scoped matrices, not from the draft. Isolated judge: 5696 at the first C++
compile, 135, then **0**, and the app's judge accepted it. "Rows" below are differing instructions with stack offsets and temporary numbers set
aside, from one change at a time:

- The member store: an inline setter with a test, `void setOn(u8 v) { if (v) on = 1; else on = 0; }`, called with a constant (39 -> 27 rows). The
  test folds away late, so the store is in a block of its own when the member's address is chosen. `{ on = v; }`, a direct store, a reference, a
  pointer local, a cast, an accessor returning the address: all fold.
- The function's own address in a table in its file (`ido-as1-switch-own-address-makes-body-a-loop.md`): 27 -> 6. The ROM's class table has it.
- `switch (kind) { case 8: ..; default: .. }` for two `if (kind == 8)` whose value the target holds in `$v1`, not a `$t` register: 47 -> 39.
- A vtable pointer in the middle of a member: a base class that ends with it, and a derived class with the fields after it. NCC puts it after the
  fields of the class that declares the first virtual function.
- The back end is 5.3: with `mipspro-7.2.1-ncc` (7.1's) the final source differs in 10 rows.

Then the frame: each matrix's distance from the frame's top gives how many words are declared above it, block by block.

Failed experiments that would otherwise be repeated:

- Multiple inheritance and converting `self` to a base pointer: NCC adds null tests (400 rows). `((Base &) *self)` too.
- `object.virtualMethod()` on a member whose class declares the virtual functions itself calls the method directly, with or without `(&object)->`.
- An unused `s32 pad;` takes no word under this front end: only a local that is used does.

What is controlled evidence and what is one function:

One function, judged exact. The setter, the table and the back end were each undone alone in the final source: 18, 23 and 10 rows.
