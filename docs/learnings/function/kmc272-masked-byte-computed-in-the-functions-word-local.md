---
title: A masked byte stored and passed is computed in the word local used earlier
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

An 89-instruction N64 sound-channel update (a volume product, clamped and scaled, then a pan). Two groups were left at 135.

- `sh $v1, 0x98($s0)` stood before the call's address arithmetic in ours and after it in the target: the store is a record
  member, not `*(u16 *)(p + 0x98) = vol` (135 -> 15; decomp-repair `offset_store_one_member_record` does it).
- the target has `andi $v1, $v0, 0x7F; move $a2, $v1; sb $a2, 0xB6($s0)`, ours `andi $v0; move $a2, $v0; sb $v0`, with the pan
  in a `u8` local of its own. The pan was computed in the volume's local: `vol = ((a * b) >> 7) & 0x7F; p->oldPan = vol;
  f(.., vol);` (15 -> 0, the app's judge). A value set in several blocks is allocated by global.c, after the block's own
  temporaries, so it can't take the `$v0` the shift dies in.

No help: 288 spellings with a second local of any integer type between the shift and the store (15 at best).

Controlled: decomp-repair `masked_byte_argument_in_dead_word_local` makes the second edit from the 15 and the judge gives 0;
alone, on the saved best, 120.
