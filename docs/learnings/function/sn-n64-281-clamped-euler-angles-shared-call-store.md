---
title: sn n64 281 one store behind if/else arms and a constant after the call
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float
evidence: observation
date: 2026-12-29
---

A 135-instruction Euler angle extraction, `sn-n64-281` `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float` `-mfp32`. Saved best 530: the angle and the constant zero
sat in swapped float registers. A matched twin's C, with this function's offsets, was exact at once.

Minimal edits from the draft, each no better alone (680, 617), exact together:

- one `*dst = first;` behind the if/else instead of a store in each arm;
- `third = 0.0f;` after the call in the else arm, not before it.

decomp-repair rule `arm_call_store_after_join`. One function, measured with the app's judge.
