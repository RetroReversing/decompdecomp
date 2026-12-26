---
title: Three KMC GCC 2.7.2 near-misses written once from the target with records, and the repairs that reach them
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the functions looked like: three N64 functions whose saved bests stood at 1631, 1661 and 1665. Each was written
once from the target with typed records instead of tuning the best. The app's judge confirmed all three at 0.

1. A controller-pak and rumble scan (168 instructions, 1631 -> 15 -> 0).
   - The status byte is a member of a 6-byte pad record (`pads[i].errno`). The draft's flat `D[i * 6]` made GCC hoist
     the table's address into one more saved register; the member keeps it in the load (`lui $at; addu $at; lbu`).
   - `for (i = 0, bit = 1; i < n; i++, bit <<= 1)` with a `u16` counter. `bit = 1;` before the loop gave 455.
   - `or $v0, $s2, $v0` (the mask first) for a byte global ORed with a mask. A word mask gives `or $v0, $v0, $s2` for
     `G |= bit;` and for `G = bit | G;` (15). A mask declared `u8`, `s8`, `u16` or `s16` with `G = bit | G;`, or the
     byte read into a word local first (`s32 v = G; G = bit | v;`), gives the target. `u32` and casts on either
     operand do not.
2. A message setter that scans its string in place (109 instructions, 1661 -> 220 -> 0).
   - The scan loop is a matched look-alike's, pasted unchanged: `while (*p != 0)`, a `u8` toggle, and a block-local
     `u8 c` with pairs of bounds.
   - The test after the loop reads the same string unsigned (`*(u8 *) s == 0`): `lbu` in the target, `lb` in the loop.
   - `t += (x != 0) ? A : B` and `(x == 0) ? B : A` differ: the target's `beql` took the first (220 -> 0).
3. A model drawer that writes five display-list packets (104 instructions, 1665 -> 0 at the first compile).
   - One block a packet, `{ Cmd *p = g++; p->w0 = ..; p->w1 = ..; }`, with records for the model, the animation (its
     two matrices an array member) and the object. The draft took all the pointers off the cursor before the stores.

What the library could not do before, now rules in decomp-repair (scores from the saved bests):

- `byte_or_word_mask_first` (5 -> 0 at the end of the chain 1631 -> 730 -> 65 -> 15 -> 5).
- `signed_byte_pointer_compare_unsigned_read`, `string_scan_empty_guard_dropped`, `xor_toggle_flag_byte_local` and
  `subtracted_range_byte_local_bounds` (941 -> 641 -> 341 -> 236 -> 0).
- `packet_pointers_stepped_at_each_packet` (1665 -> 110, then 0 with two families together).
