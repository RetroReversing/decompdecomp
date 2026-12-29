---
title: A bounce written in both arms, a for on the global and an early record copy (old_agbcc)
kind: function
compiler: old_agbcc -mthumb-interwork -O2
evidence: controlled
date: 2026-12-29
---

A 78-instruction GBA thumb loop over an array of object pointers: position plus speed, bounced off a minimum or a
maximum, the speed negated or zeroed by a flag, a changed high byte marked dirty. The target keeps the global's address
in `ip` (`mov ip, r1` before the loop, `mov r1, ip` at its end) and a second copy of the object in `r8`.

The saved best (1060; agbcc 1055) had `goto flip;` from one arm into the other, the address in two pointer locals and a
guarded `do`/`while`. Exact:

- `for (i = 0; i < D->count; i++)` on `extern Work *D;`, no address local;
- `y = lim - (y - lim);` and `y = lim + (lim - y);`, each followed by its own
  `if (flags & 0x2000) vy = -vy; else vy = 0;`. The compiler merges the two tails, and stores the zero left by the
  `ands` for the `else`, which is what looks like a shared `goto` tail;
- `body = obj;` right after the null test, used only for the last `body->y = y;`;
- the shifted value in a local of its own, first in `if (level != obj->level)`.

A typed plain rewrite scored 1345 without the copy and the separate shifted value, and 0 with both. From the saved best nearly every edit
alone is worse (the copied tail 2045, the global with the `for` 1835); decomp-repair `thumb_bounce_shared_flip_into_arms`
then `thumb_literal_handle_alias_guarded_do_for` (#7894): 1060 -> 780 -> 0.

agbcc gives 10 for the same C: `ldrb r0` where the target has `ldrb r6` for the second limit. Two rows like that, of a
scratch register alone, are a reason to try the other compiler before any spelling.

One function; the scores are controlled (isolated judge, 0 confirmed by the app).
