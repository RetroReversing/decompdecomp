---
title: IDO 5.3 -O2: a frame-buffer strip drawer is one loop unrolled four times, and one statement before a packet moves a shared constant's register (8345 -> 0)
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 357-instruction N64 function (`aero-fighters-assaul` `func_8021D44C`) that draws the previous picture back: twenty two-word
display-list packets of set-up through a global cursor, then a `do` loop with four copies of "image, load block, texture
rectangle, two half words", each with an image address of its own (three of them spilled). The best was 8345 under the project's
ido-7.1. The sign of 5.3 is a shift kept through a temporary, `sll $t7, $s4, 2; andi $t9, $t7, 0xFFF; ..; move $s4, $t7`.

The source change, and the measured result before and after (scores, `fast_judge` under ido-5.3, then the app's verdict):

| Edit, in this order | ido-5.3 | ido-7.1 |
|---|---|---|
| typed: `{ GfxCmd *g = G++; g->w0 = A; g->w1 = B; }` a packet, one `for (i = 0; i < 240; i += 3)`, `y * 4`, image `0x3FF880 - i * 640` | 7957 | 8204 |
| the edges as `y << 2`, the colour bytes masked with `& 0xFF` | 2997 | 5447 |
| the shifted edge cast before its mask, `(u32) (y << 2) & 0xFFF` | 50 | 2866 |
| `tlut = &rec->palette;` before the packet that sends `*tlut + 0x80000000` | 0 | |

- **`* 4` or `<< 2`.** IDO reduces a multiply of the counter to a stepped value of its own, so `(240 - i) * 4` becomes more
  counters. A shift is left alone, and the unrolled copies share it.
- **The cast stops the masked value from being shared.** Each strip's upper edge is the next one's lower edge. With
  `(y << 2) & 0xFFF` 5.3 shares the masked word; the target shares only the shift. A cast of `y` itself (`(u32) y << 2`) is no
  help (3033 against 2953); on either one of the two words, after the shift, it is enough.
- **One statement before a packet moves a register far away.** The last difference was 0xE7000000, which two packets share:
  `$s1` in the target, `$s2` in ours. The packets' own pointers all end in `$v0`, but each still takes part in the colouring, and the constant
  gets what they leave. Deleting any one of the first nine packets gave `$s1`; deleting any later one did not. A local
  set between the ninth and the tenth has the same effect without changing an instruction.

Failed experiments that would otherwise be repeated:

- For that register: the loop as `do`/`while` (305), the edges' locals in any place or order, the image address in a local, every
  order of the two stores, the packets on one line, up to 24 dead assignments ahead of the packets, casts of the constant: `$s2` every time.
- A packet as `g = G; G = g + 1;` gives `$s1`, but its pointer then lands in `$a0` (20). One pointer shared by two early packets moves the record's pointer (380).
- The loop over 80 strips with `i * 3` (8644 to 10768), and `y` as the loop's counter (3870).
- Both C++ front ends: 6003 (`ido-5.3-ncc`) and 11133 (`ido-7.1-ncc`).

What is controlled evidence and what is one function:

One function. The scores are measured. That the packets' pointers push the constant up is inferred from the deletions, not read from
the allocator's listing, and that the original had a palette pointer is a guess: a copy of the record's pointer in the same place gives the same registers.
decomp-repair #5851 has the steps as rules: `m2c_unrolled_strip_rectangles_for`, `packet_physical_address_member_pointer`, and wider
`global_packet_split_stores_postincrement` and `m2c_packet_colour_bytes_macro_masked_members`. They take m2c's untouched draft from 18463 to 0.
