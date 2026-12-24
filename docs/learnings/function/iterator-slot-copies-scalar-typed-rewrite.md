---
title: A list relink helper with unread iterator copies, rewritten by hand: six two-word slots, an unfolded head address and a word-sized value (777 -> 0)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mfp64
evidence: verified
date: 2026-12-24
---

A 41-instruction N64 function (SN GCC 2.8.1, `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`) that unlinks a
node, links its item into a global list and redraws. The target's frame is 0x48: five pointer stores into slots 8 bytes
apart at 0x10..0x30, most never read, and the list position at 0x38. The same shape as
`iterator-slot-records-and-one-shot-scoped-flag-stores.md`.

The source change, measured with the app's judge (saved best 777, then 0):

- `typedef struct { void *p; s32 pad; } Slot; Slot slots[6];`: `slots[5].p` is the list head, then
  `slots[3].p = slots[4].p = slots[1].p = item;` before the call (the chain's right-to-left order gives the target's
  0x18, 0x30, 0x28 store order; `slots[1].p = slots[4].p = slots[3].p` scores 2 points higher, 272 against 270),
  `slots[2].p = slots[3].p; slots[0].p = slots[1].p;` after it.
- `head = gameState; slots[5].p = head + 8;` through a local (or an inline helper), so the `+ 8` is not folded into
  the symbol (400 folded).
- A field read once and stored then passed on is one `s32` local (`lh` and no `sll`/`sra`).
- `item = obj->item;` read into a local before the head address (without it, 446).

The library's `m2c_iterator_slot_records` rule already takes the m2c draft's `void *spNN` slots; it did not take the
saved best's `s32 spNN` slots. Widened (RetroReversing/decomp-repair#5439), its child from the saved best scores 0 on
its own.

Failed experiments that would otherwise be repeated: by-value iterator records written as inline C functions
(`insert(pos, n)`) with `char z[0]` reach 431 but give a 0x50 frame; two-word records passed by value copy both words
(1871 to 2151); a one-pointer struct without the zero-length member keeps the slots in registers (882).

What is controlled evidence and what is one function: one function; the rule's child was measured on this one.
