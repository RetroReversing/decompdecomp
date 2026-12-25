---
title: IDO 5.3 -O2: a float to fixed-point matrix needs a signed s16 low half and clamp blocks on several source lines
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

A float matrix to N64 fixed-point conversion in an N64 flight game (`aero-fighters-assaul` `mtxToFixedPoint`), unrolled
by hand: each element is `trunc.w.s` of the value times 65536, clamped with a printed overflow message, and stored as a
high and a low halfword. It looks like libultra's `guMtxF2L` but is the game's own (own messages, a deliberate write to
address 1). The profile changed from `ido-7.1` to `ido-5.3`. Local judge, then the app: 9443 (saved best) to 0.

- One block-scoped `s32 v` per element, and the low half stored in a **signed** `s16` array as `v & 0xFFFF`: the value
  then lives in temporaries, and no `andi` is emitted. 755 to 170 under `ido-7.1`, 120 under `ido-5.3`.
- The clamp blocks written over several source lines instead of a one-line macro: 120 to 0. as1 breaks scheduling ties by
  line number, so with everything on one line the `lui $at` of the limit and the `addiu` of the message changed places.

One function. See also the finding "IDO as1 line numbers order same line stores".
