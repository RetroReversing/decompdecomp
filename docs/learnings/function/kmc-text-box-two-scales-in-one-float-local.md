---
title: A text box layout: two scales and their reciprocals in one float local
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A text box layout of an N64 game, 183 instructions: a loop that wraps lines into a table, then two sizes turned into sprite scales. The target
divides twice into the same register for each scale (`div.s $f12, $f0, $f2; add.s; div.s $f12, $f6, $f12; mul.s`).

The scale, then its reciprocal, are one local, used for both sizes:

```c
scale = D_w / 60.0f;
D_x -= (s32) (2.0f * scale);
scale = 1.0f / scale;
D_sx = scale * 1024.0f;
scale = D_h / 55.0f;      /* after the first scale's last use */
D_y -= (s32) (2.0f * scale);
scale = 1.0f / scale;
D_sy = scale * 1024.0f;
```

Measured with the app's judge, from the saved best (1850): the reciprocals in place 1265, both scales in one local with `-=` 435, the leftover
fence and a sum's temporary 15, the loop's offset stepped in place (`pos += n; .. pos += n;` for `t = pos + n; .. pos = t + n;`) 0. Alone, one
local for both scales is worse (2950).

The typed rewrite reached 0 too. Its line table is written through two pointers set from a third inside the guard
(`line = D; length = &line->length; start = &line->start;`): set straight from the table, `start` takes the address itself and one `move`
is missing (115). The table indexed by a counter (1978) or through `&D[i]` (775) does not give the two stepped pointers.

Verified on this function. decomp-repair rules `scaled_reciprocal_in_place`, `second_scale_quotient_into_first_local` and
`running_offset_through_temp_stepped_in_place` (#6520); with the library's own steps between them the best goes to 0.
