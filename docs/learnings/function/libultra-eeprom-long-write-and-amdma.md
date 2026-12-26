---
title: libultra's osEepromLongWrite/LongRead and __amDMA are exact from the SDK source shape; one dmaState record decides the free-list address
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: three N64 functions in the libultra stretch
of a game, all under the game's own profile (no change). Two twins of 99 instructions: a block number tested with
`sltiu 0x41`, then a loop of `osEepromWrite` (or `osEepromRead`), an inline 64-bit product, a call of the 64-bit
division helper with `lui $a3, 0xF` / `ori 0x4240` as its divisor, `osSetTimer` and `osRecvMesg`. And 114 instructions
beside the audio manager: a flag test, a walk of a used list, `alUnlink`, `alLink`, `osPiStartDma`.

The source change, and the measured result before and after (scores, the judge used): isolated judge, then the app.
- `osEepromLongWrite` / `osEepromLongRead`: 2651 -> 0 each, in the first compile of the SDK's shape: a `u8 address`
  parameter stepped in place, `while (length > 0)`, `ret = 0` before the range test, and
  `osSetTimer(&timer, (u64) 12000 * osClockRate / 1000000, 0, &mq, &msg)`. This SDK build divides by 1000000; the
  later headers' `osClockRate / 15625` form would call the helper twice or fold differently. The saved best called the
  division helper with two arguments and dropped its result, so it was a wrong program. From that saved best, the
  `u64` countdown alone gives 555, and `ret = 0` moved above the range test (`constant_above_branch`) then gives 0.
- `__amDMA`: 2543 -> 715 with the SDK's shape and the two list heads as separate globals, -> 0 with the heads as members
  of one record (`dmaState.firstUsed`, `dmaState.firstFree`). As a scalar, `lw $s1, %lo(firstFree)($s1)` folds the
  address into the load; as a record member the target's `lui $v1; addiu $v1, %lo; lw 0($v1)` keeps it for the store
  after the null test. A one-member record at the free head's own address is exact too.
  The saved best was a wrong program here as well: it read the used head again after storing the new node in it, so
  the node pointed at itself and the old head's back link was missing (`sw n, 4(old)` in the target). Fixing that alone: 1275.

Failed experiments that would otherwise be repeated: earlier workers spent 14 to 18 attempts on the twins' register
rows while the lost quotient stood. From `__amDMA`'s saved best the chain stalled at 85 and 55: the early
`return osVirtualToPhysical(expr);` needs the buffer local of the final return (220 alone) together with `delta`
computed once after the join (155 alone); the pair is 0. Merging the loop's `buffEnd` with `delta` (55) is a dead end.

What is controlled evidence and what is one function: the exact bytes are the judge's for all three. The record-member
address is controlled on one function (the same C with the scalar declaration differs only there). decomp-repair rules
that carry the steps: `discarded_u64_quotient_timer_countdown`, `list_push_front_lost_old_head`,
and two new spellings in `mask_at_use_shared_call_local`. With them the greedy chain goes from both saved bests to 0.
The same `__amDMA` source under SN GCC 2.7.2 is in `sn272-audio-dma-callback-reference-source.md`.
