---
title: agbcc expands a halfword member store as a bit-field, whose zero a later constant argument picks up unless a two-arm minimum stands between
kind: function
compiler: agbcc -O2 -mthumb-interwork
evidence: verified
date: 2026-12-28
---

A 142-instruction GBA function (The Land Before Time, `sub_0800B0E8`, `agbcc -mthumb-interwork -O2`): a loop counts a
map's entries of one type, an array of 0xB4-byte objects is allocated, and a second loop writes each entry's index with
`strh`, looks up its two corner points and calls an initialiser with their smaller x and y, a `0` and a `-1`. The saved
best was 320, nearly all registers.

What the listing said: after the `strh` the target loads the entries pointer again (`ldr r0, [r6, #0xc]`), and before
the call it builds the zero in place (`movs r1, #0; str r1, [sp, #4]; subs r1, #1`).

- `entries[i].index = n` (a halfword member) goes through `store_bit_field`: `(x & 0) | n`, on a `mem` in alias set 0.
  It conflicts with every load, so the pointer is read again, as in the target. `*(s16 *)(p + 0x16) = n` does not
  conflict, and the reload is missing.
- Its `x & 0` also leaves a zero in a register right after the type test (`movs r2, #0; mov sb, r2`), and cse hands it to
  the call's `0` argument across two calls: one more saved register, everything after it shifted.
- A minimum written `v = b->y; w = a->y; if (v < w) w = v;`, a `?:` or an inline helper is one overwriting arm, which
  cse follows past. `if (b->y < a->y) { y = b->y; } else { y = a->y; }` ends cse's block, and the zero is built at the call.

Scores (isolated judge, the match confirmed by the app), on a typed rewrite from the listing:

- cast store: 1455, with the staged minimum 1035 (reload missing);
- member store with `?:`, an inline `Min` or one arm: 3370 to 3805;
- member store with both arms: 65 through an `entry` pointer local, 0 with `entries[i]` written at each use;
- the same with the arms' test turned round: 475 (`a->y > b->y`), 1605 (`>=` or `<=`);
- `sizeof(Object)` at each use instead of one `size` local set before the first loop: 385.

On the saved best: the minimum alone 320, the store alone 2125, both 110, then the base pointer of each loop and the
entry's base in locals of their own, 0. decomp-repair's `thumb_member_extreme_both_arms_beside_halfword_member` makes the pair as
one child, and `reused_temp_own_local` with `local_web_split` finishes it.
