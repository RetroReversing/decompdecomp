---
title: score sheet drawer, a copied compared value and locals shared or split (SN GCC 2.8.1)
kind: function
compiler: SN GCC 2.8.1 -O2
evidence: verified
date: 2026-12-24
---

A 638-instruction N64 score sheet drawer (`sn-n64-281 -G0 -mips3 -O2 -mcpu=VR4300 -mhard-float -mfp64`): rectangle calls
in a `while (1)` loop, two virtual calls through a vtable of `{s16 delta; s16 index; fn}` slots, `(s16)` text positions.
The saved m2c draft stood at 2850; a plain typed rewrite judged 6405 at first and 0 after these steps (isolated judge,
confirmed by the app):

- A block's object pointer is its own block-local in each block. One `scores` variable for all of them is a global
  pseudo in a saved register (3595 -> 2115; a later one for the `>= 3` test 790 -> 525).
- `x + 2` draws written as `cx + 2` let `loop.c` make the second cursor itself; a hand-kept `inner += 0x20` does not
  (1320 -> 810).
- `end = cx - 2; left = x + width;` before the call keeps `(cx - 2) - (x + width)` from folding (525 -> 350).
- `rec = &playerPinRecords;` inside the loop, then `rec->active` and `rec->frame`, for the `addiu $v1, $s4, %lo` then
  `lw 0x2C($v1)` pair (350 -> 160).
- The first of two text values is held in the loop's later cursor variable (`tx = scores->money; format(tx, buf);`):
  it trades `$s2`/`$s3` between that cursor and the loop counter (160 -> 115). A separate `money` local leaves 9 rows.
- The last rows: `n = scores->pins; n_arg = n; c = 0; if (n != 1) c = 's'; sprintf(buf, fmt, n_arg, c);`. Without the
  copy the load goes straight into `$a2`; the target loads `$v1`, clears `$a3` first and moves `$v1` to `$a2` in the
  branch's delay slot (115 -> 0). decomp-repair rule `compared_value_argument_copy` writes it.

Failed on the last rows: ternary arguments (the format's `lui` is made early), the call in both arms, `char`/`u8`
suffix types, inline helpers for the suffix or the whole call, reusing other locals for the count.
