---
title: IDO 5.3 -O2 - two virtual calls share one vtable local, so the object takes $v0 and the vtable $v1
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

What the function looked like: 220 instructions (`aero-fighters-assaul/spawnStagePlane`). Four six-word constant
tables copied into the frame through `$at` (`lw $at; sw $at`, the sign of IDO 5.3 here, the project default is 7.1), a
virtual call that fills a 4x4 float matrix, a float clamped between two constants, a spawned object with a second
virtual call, then plain calls.

The source change, judged by the app's judge under the profile above, from a first typed rewrite:

- 688 -> 669: the angle constant first in its products (`0.0174533f * heading`).
- 669 -> 35: locals and two unread words that give the target's frame.
- 35 -> 25: the call before a lone member store is declared `s32`, not `void`. Nobody reads the result, but it keeps
  `$v0` busy, so the object pointer loaded next goes to `$v1` (`lw $v1, 0x3F0($s0); sb $zero, 0x968($v1)`).
- 25 -> 0: both virtual calls read their vtable pointer into the same local. With a local each, the first vtable
  pointer takes `$v0` and its object `$v1`; the target has `lw $v0, K($sp); lw $v1, 0x1A0($v0)`.

From m2c's untouched draft the same end is reached by rules (decomp-repair PR 5674): 18352 -> 8546 (tables as records),
8467, 6125 (matrix), 6044, 769 (clamp), 46 (slot temporaries), 36, 11, then 0 with `ido_sp_frame_gaps`.

Failed experiments: the library before those rules, all families from the draft, stopped at 16338. Sharing the vtable
local without repairing the frame can look worse (46 -> 638), because dropping one word moves an 8-byte aligned frame.

What is one function: all of it. The unread-result rule is the one `ido-empty-if-on-call-result-makes-v0-busy` and
`ido-inlined-getter-result-makes-v0-busy` describe, met here in a plain call.
