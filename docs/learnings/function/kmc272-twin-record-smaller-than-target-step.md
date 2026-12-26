---
title: A twin's record smaller than the target's pointer step gets a tail pad
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 34-instruction N64 leaf: a clamp of the second parameter to 0..127, then a loop over sound channels that stores two
bytes in each record whose handle matches. The saved best was a whole file adapted from another game's matched twin and
stood at 150 with one row left: the pointer step in the loop's branch slot, `addiu $v1, $v1, 0x130` in the target and
`0x120` in ours.

Source change: the record type of the twin is 16 bytes shorter than this game's, and every member the function reads is
already in place. Trailing bytes up to the target's step make it exact (150 -> 0, the app's judge). A small typed source
with the same loop and a 0x130-byte record is 0 too. The matched neighbours that walk the same global already had the
size: look at them before tuning a near-match by hand.

Failed before (earlier agents' notes): rewrites of the clamp and the loop, 1280 to 2370, because they kept neither the
`for` with the pointer beside the counter nor the clamp as `if`/`else if`.

Controlled: decomp-repair `record_tail_padded_to_target_stride` makes the one edit from the saved best and the judge
gives 0. One function.
