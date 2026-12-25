---
title: GCC 2.96 for GCC 3.0 code: `sub sp` before the first zero is -mno-sched-prolog, and one dead step marks two frame addresses (GBA)
kind: finding
compiler: camelot-gcc (GCC 2.96) -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks -mno-sched-prolog
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 106-instruction Thumb list builder. A buffer on the stack is
cleared, then a loop loads a record into the frame, tests two bits of its flags and calls helpers with both. The target starts `sub
sp, #0x38; movs r3, #0; mov r9, r3; add r3, sp, #0x20; mov r8, r3` and keeps the record's address twice, `mov r11, sp; mov r10, r11`.
Plain typed C is exact under a scratch GCC 3.0 `-O2`.

The source change, and the measured result before and after (scores, the judge used): the isolated judge under 2.96, then the app
recorded 0 for the function and its copy at another address.

| step | flags | score |
| --- | --- | --- |
| plain typed C | `-freorder-blocks` | 2740 |
| the buffer's pointer stepped, `l++; l--;` (gba-gcc296-frame-address-priority-of-gcc30) | the same | 105 |
| `l = last; do { } while (0); l -= sizeof(Ent); l = last;`, the item pointer set after it | the same | 60 |
| the same | and `-mno-sched-prolog` | 60, another row |
| and the last call, the stores and the `return` in one `do { .. } while (0)` | and `-mno-sched-prolog` | 0 |

The rules, read in the dumps (`-da -fsched-verbose=5`) and the source:

- The record's second register is made by gcse, so no step in the C reaches it. cse writes the REG_EQUAL note that halves a priority when
  it has met the address's expression before in the same extended block. A dead `l -= sizeof(Ent)` (the record lies one record below the
  buffer) shows it to the second cse. The empty loop ends the first cse's block, so the expression stays hidden from gcse, which would
  otherwise share the address from there.
- The two rows at the head: 2.96 reloads `r8 = sp + 32` as a constant and an add, so the zero's chain is one insn longer than the stack
  adjustment's and goes first. `-mno-sched-prolog` puts a blockage after `sub sp`. It puts one after `add sp` too, which then goes above
  the last store. A loop note between the result's copy and its use puts the store first again.

Failed experiments that would otherwise be repeated:

- For the head, without the flag: a fence round or beside the zero, with or without a label before it (60). A loop note before the first
  insn falls outside the basic block; with another set before the fence that set is scheduled first (245). `-frename-registers`
  430, `-mtune=arm7` 390, `-mtune=arm9tdmi` 240.
- For the tail, with the flag: the last store alone, the `return` alone, or both without the rest in the fence 120; without the call 60.
- A pointer to the record, stepped before the loop, in the loop's guard or used for one of the two reads: the two registers become one (1020 to 1355).
- `t = last; l = t; f(t, ..)`: cse makes the two one again (2325 at best).

What is controlled evidence and what is one function: each row is one edit on one source. The flag also takes the head's rows off another
open function of the game (1255 -> 1240, the tail's row left). The dead step, the fences and the flag are levers for judging 3.0 code
under 2.96, not the original's C.

decomp-repair #5747 has both edits as rules, `thumb_frame_buffer_and_loop_record_known_to_registers` and
`thumb_tail_and_return_in_one_fence`: 2800 -> 60 -> 0 from the plain C. The GBA profile probe does not try the flag yet (on the repair list).
