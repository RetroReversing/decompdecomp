---
title: agbcc pointer and parameter copy order near misses
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: observation
date: 2026-12-30
---

Four GBA near misses under `agbcc -mthumb-interwork -O2`, each a register or operand order difference, all 0 on the
app's judge after the change.

- Two cursors from one address. Target `adds r0, r0, r1; adds r5, r0, #0`, ours `adds r5, r0, r1; adds r0, r5, #0`:
  advance the base first (`base += 0x404; cur = (s16 *) base; ret = cur;`). Every spelling of `cur = base + 0x404`
  (chained, swapped, set twice) stayed at 10.
- A parameter copied into a local that is reassigned later. Target `adds r3, r0, #0; adds r4, r1, #0`, ours the other
  way round: drop the local and assign the parameter itself.
- A sum of a symbol and a scaled index added both into a register: an `extern u16 D[];` subscripted `&D[i]` with `i = y
  * 16 + x` (10 -> 0); a cast constant `(u16 *) 0x02031D88 + i` keeps the literal in another register, and
  `[][16]` subscripts change the shifts.
- A list of 8-byte records walked by an `s16` counter: `for (i = 0; list[i].key != -1; i++) f(&list[i]);` gives `adds r4,
  r4, r5` in the loop test, where hand byte arithmetic gives `adds r4, r5, r4` (5 -> 0).

Evidence: one function each.
