---
title: agbcc expands a subscript store into a local array as a masked insert; *(buf + 1) stores directly
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-27
---

What the function (or case) looked like and the exact compiler and flags: an 84-instruction GBA function (`agbcc
-mthumb-interwork -O2`) that fills `u16 buf[4]` with a sprite's three attribute words and copies it by DMA, three times.
The target stores the words with `strh` through fresh `mov rN, sp` copies.

**The rule.** `buf[1] = v;` on a local array expands as an insert: the old halfword `and` a register holding 0, `ior` v,
then the store. cse and combine fold it when the value is a constant, or when nothing else uses the zero. In a run of
stores the constant ones share that zero register, and the computed one then keeps `movs r4, #0 ; ... orrs r6, r4`.
`*(buf + 1) = v;` (and a store through a pointer) expands as a plain store. The other way round, `*(buf + 2) = 0xE780;`
makes the constant a halfword pseudo first and leaves a copy (`ldr r4, =K ; adds r2, r4, #0`) that the subscript form
has not. So the two spellings are different code, per element.

The source change, and the measured result (standalone judge, then 0 in the app): all elements as subscripts 1255, all as
`*(buf + n)` 1370, `buf[0]` and `buf[2]` as subscripts with `*(buf + 1)` for the computed word 0. decomp-repair rule
`thumb_local_halfword_array_second_store_by_pointer` (#7737).

What else that function needed, from a saved best of 255 full of fences and a never-true test: `s32 y = 0x38;` with each
word written out from it (`(u16)y | 0x4000`, then `(u16)(y + 8) | 0x4000`), no shared flag local. `y | 0x4000` without
the `(u16)` leaves two rows. The literal `0x4000` written each time gives `movs r2 ; lsls r2 ; adds r5, r2, #0`, a halfword
constant built in a word register and copied, which no flag local gave.

Failed experiments that would otherwise be repeated: `struct { u16 a, b, c, d; }` for the buffer (24 or more differing
opcodes), a pointer local over the array (the stores before the DMA are deleted), `vu16` elements (15 differing opcodes).

What is controlled evidence and what is one function: the zero was read in the rtl, cse and combine dumps, and dropping
the store after the computed one makes it go. One function matched.
