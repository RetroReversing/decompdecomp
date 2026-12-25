---
title: A terminated text buffer on the stack whose address gets no register, and a list drawer's clamp and loop (GBA)
kind: function
compiler: camelot-gcc (GCC 2.96) -O2's passes at -O1, -freorder-blocks, -mthumb -mthumb-interwork -mcpu=arm7tdmi
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 212-instruction Thumb list drawer. It clamps the first
visible row, then copies each row's text into `u8 text[0x15]` and draws it. The flags are those of
[gba-gcc296-o2-passes-at-o1-keep-the-constant-arm](../finding/gba-gcc296-o2-passes-at-o1-keep-the-constant-arm.md). The target
builds the buffer's address at every use: `add r2, sp, #0x24; strb r3, [r2]` for the terminator, `add r3, sp, #0x10; adds r0, r3,
#0` at each call. The game is GCC 3.0 (gba-gcc-296-near-misses-are-gcc-30.md): plain typed C is exact under a scratch 3.0 `-O2`.

The source change, and the measured result before and after (scores, the judge used): the saved best was 11387. The app then recorded 0.
Each row undoes one step of the final C, isolated judge:

| step undone | GCC 3.0 `-O2` | 2.96, the flags above |
| --- | --- | --- |
| none | 0 | 0 |
| the buffer by name, not through `t = text; t++; t--; t[0x14] = 0;` set at the head | 0 | 4281 |
| `if (first < 0) first = 0; else if (first > limit) first = limit;` as two `if`s | 3350 | 3350 |
| the flag kept for the last call as `u32` (or `s32`), here `u16` | 2910 | 2910 |
| `do { e = *p++; if (e == 0 \|\| y >= bottom) break; .. } while (y < bottom);` as a `while` | 3545 | 5230 |
| the bottom row in a local (`cmp r4, #0x9A; blt`), here the literal (`cmp r4, #0x99; ble`) | 700 | 700 |
| `left--; y += 0xB;`, here the other way round | 220 | 220 |

Get the C exact under 3.0 first: all but the first row are the original's shape, and only the first is about 2.96. Under plain `-O2
-freorder-blocks` the final C is 120.

The rule: the terminator's address must be made by reload, not by an instruction of its own. The base of `text` is a
register set to a frame address. With a REG_EQUAL note its priority is halved
(gba-gcc296-frame-address-priority-of-gcc30.md), it gets no register, and reload writes `sp + 0x24` at the store. That also
starts reload's choice of scratch registers at `r2`, so the next constant takes `r3`, as in the target; a separate pointer for
the terminator leaves the scratch registers of the head and the loop one step off (570 to 695).

Failed experiments that would otherwise be repeated:

- Two pointers, one stepped at the head and one before the loop: 3766. The pointer stepped at the first call in the loop: 4266 under `-O2 -freorder-blocks`.
- `end = &text[0x14]; *end = 0; t = end - 0x14;`, `t = text + 0x14; .. t -= 0x14;` and the like, instead of the steps: 4281 to 4731.
- `y = 0x21;` above the pointer's set: 715. `-fno-gcse` with the final C: 3070.
- The first buffer call's mask in a local (`mask = 0x2000`): the constant is loaded inside the loop.

What is controlled evidence and what is one function: each row is one edit on one source. The reload of `sp + 0x24` was read in 3.0's
`.greg` dump; that 2.96 does the same from the stepped pointer is inferred from its output. The steps are a lever for 2.96, not the original's C.

decomp-repair #5790, `thumb_terminated_frame_buffer_address_from_head`, makes that edit: 4281 -> 0 from the plain typed C.
