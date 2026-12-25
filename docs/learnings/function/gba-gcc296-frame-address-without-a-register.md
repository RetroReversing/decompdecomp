---
title: "GCC 2.96 on the GBA: `add r3, sp, #0; mov r11, r3` is a frame address that got no register of its own"
kind: function
compiler: camelot-gcc (GCC 2.96) -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks -fno-gcse
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 120-instruction Thumb list builder with a 0x20-byte
record and a 0x18-byte buffer on the stack, both used by a loop full of calls. The game is GCC 3.0
(docs/learnings/finding/gba-gcc-296-near-misses-are-gcc-30.md): the plain typed C is exact under a scratch GCC 3.0 `-O2`.
Under 2.96 the registers were wrong, and three places had other instructions:

| target | 2.96 from plain C |
| --- | --- |
| `add r3, sp, #0; mov r11, r3` before the loop | `mov r11, sp` |
| `add sp, #-0x38` and then the first `movs r3, #0` | the other way round |
| `mov r3, sp; ldrb r2, [r3, #0x1b]` for a second read of a member | through the register that holds the record's address |

The rule: the value copied into r11 is a pointer that global.c left without a register and that is known to equal a frame
address. Reload then writes the address into r3 with one instruction and copies it. 2.96 does it when that pointer

1. has a note of its value (`p = &x; p++; p--;`, docs/learnings/finding/gba-gcc296-frame-address-priority-of-gcc30.md);
2. is live through the loop, so that all eight saved registers are taken;
3. has more than one use when `update_equiv_regs` (local-alloc.c) runs. With one use that pass writes the address into the copy.

A use inside the loop that only the combine pass can fold to nothing gives 2 and 3 without an instruction: `(((u32) p << 1) & 1)`
added to a call argument. The order in the first block follows: the buffer's address takes one instruction less, so the stack
adjustment is no longer behind the counter's zero in the scheduler's priorities.

The source change, and the measured result before and after (scores, the judge used; isolated judge, then the app recorded 0
for the function, and its copy at another address was matched by the app from the same C):

| C | score |
| --- | --- |
| plain typed C, project flags with `-freorder-blocks` | 4250 |
| the same with `-fno-gcse` | 3245 |
| both addresses as above (`k = &game; k++; k--; .. g = k;` before the loop, the same for the buffer), a third pointer stepped in its arm | 0 |
| that without the folded uses | 3450 |
| that with the buffer's pointer stepped but without its copy | 60 |
| that without `-fno-gcse` | 1450: gcse gives the read by name the pointer's register |

Two things about placing the folded use: put it before the last use of the copy in the text, or cse hands the first pointer to
the call after it (260); and put it in a call's first argument, since elsewhere it can move that argument's load (60).

Failed experiments that would otherwise be repeated:

- The copy without a use in the loop, in the first block or before the loop: `mov r11, sp` in every variant (1235 at best).
- The pointer computed from the other buffer, or `do { } while (0);` between the two: the read by name comes right without
  `-fno-gcse`, but the copy is still `mov r11, sp` (1275).
- `((u32) p & 3)`: combine does not know a frame address's low bits, so the `and` stays (1375).
- An empty loop before the counter's zero does not move the stack adjustment: the prologue goes in after its note.

What is controlled evidence and what is one function: the notes, uses and scheduler priorities were read in cc1's `-da
-fsched-verbose=6` dumps of both compilers, on one function. The stepped pointers and the folded uses are scaffolding for 2.96 and not
the original's C; with a GCC 3.0 toolchain in the app the plain C should replace them. No rule was written: the edits only pay
off as one child, and a rule cannot split the uses in a loop between two pointers (repair list 1798175050-1fdf).
