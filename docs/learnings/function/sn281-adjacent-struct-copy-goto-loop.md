---
title: a struct assignment between adjacent members, drafted as a pointer loop whose end is its destination
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32
evidence: verified
date: 2026-12-24
---

A 256-instruction N64 cue update copied a 48-byte member into the one right after it. The target builds both addresses
and an end pointer equal to the destination (`addiu $a2, $s0, 0x368; addiu $a1, $s0, 0x338; move $a3, $a2`) and loops
four words at a time. The source was `obj->saved = obj->current;`, written after the constant stores that precede the
loop in the target. m2c drafts it as a `do` loop of four word copies.

Measured with the app's judge, on otherwise exact C:

- the copy written as a hand loop (`dst`, `src`, `end = dst`): 1540; as the struct assignment: 0.
- the decomp-repair rule `adjacent_block_move_loop_assign` turns the first into the second (and takes the machine
  draft from 7925 to 6235).
- keeping the loop's final pointer values as statements after the assignment (`src = end; dst += 0x30;`): 105
  (an extra `move`), so the rule only applies when neither cursor is read again.

Other rows of the same function:

- `-mfp32` was needed: under `-mfp64` the double compare used `$f1` where the target has `$f2` (20 -> 0 with the
  typed rewrite).
- the range test `anim->frame >= n && anim->prevFrame < n` is a `static inline` helper used six times.
- the first block passes `&global` straight to both calls; reusing the later pointer local there left the address
  built through `$v0` (10).
