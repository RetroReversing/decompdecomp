---
title: agbcc: a halfword constant built as movs #0xFF, lsls #8 is stored in a u16 member; an s16 one loads it from the pool
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-29
---

What the function looked like: a 108-instruction GBA sound channel setter that stores zero or 0xFF00 in a channel's halfword three times.
The target builds the constant: `movs r1, #0; cmp r6, #0; bne; movs r2, #0xFF; lsls r2, r2, #8; adds r1, r2, #0; adds r0, #0x90; strh r1, [r0]`.
The saved best (1330) was m2c style: the global's address as a literal pointer local, byte offsets, and a `val` ladder with
`k = 0xFF; k <<= 8;`.

The source change, and the result in the app's judge: written once with the matched neighbours' records and no pointer locals
(`D_X->ch[i].pan = right ? 0 : 0xFF00;`, `D_X->flags[i] = (D_X->flags[i] & ~7) | 0x20;`), 2260 with `s16 pan`, 0 with `u16 pan`.
Through the signed member the constant is sign-extended (0xFFFFFF00), which no `movs`/`lsls` pair makes, so it comes from the
pool (`ldr r2, =0xFFFFFF00`). `0xFF00` and `-0x100` give the same code either way: the member's type decides. old_agbcc gives 0 too.

Failed experiments that would otherwise be repeated:

- The same tree with byte offsets on the global (`*(u16 *)(D_X + (i << 3) + 0x90)`): 5385, or 5235 through the literal address. The records' members matter.
- The ladder folded into the choice alone, in the saved best: 3240. The saved best's `val` and its stores made `u16`: 1330, no change.
- A pointer local for the element in the first arm: 1530 with `s16`, 1310 with `u16`. The target adds 0x8C to the base before the index, which the member written at each use gives.

What is controlled evidence and what is one function: one exact function; the member's type was the only change between 2260 and 0.
decomp-repair #7906, `thumb_high_byte_choice_member_unsigned`, makes that edit. Going from the saved best to the records is on the repair list.
