---
title: old_agbcc: a volume command typed with its neighbour's records is nearly exact at once, while no edit of the raw-offset best helps
kind: function
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-29
---

A 104-instruction GBA script command (scale a volume by a byte, store it in one of two tables, set a flag bit), in a
project whose default is `agbcc -mthumb-interwork -O2`. The saved best was 680 there (1020 under old_agbcc) after many
tries, all of them on m2c-style byte offsets. No look-alike was found, but the matched function just before it reads the
same pointer global through typed records.

**The source.** That neighbour's `typedef`s and `extern Game *D;`, its padding split for the offsets read here, every
access written as a member of `D` in place, the parameters used directly: 450 under agbcc, 165 under old_agbcc at the
first compile. The last rows were `strb r2; lsls r0, r2, #0x18; cmp r0, #0` against `lsls r0, r0, #0x19`: the store
belongs in the condition, `if ((chan->vol = E * 2) != 0) { chan->vol++; }`, 0 (agbcc: 285).
decomp-repair rule `thumb_byte_store_tested_as_condition` makes that edit, since #7880 also from `p[7] = k; t = k;
t <<= 0x18; if (t != 0)`.

**Undoing one thing from the exact C** (isolated judge, old_agbcc):

| change | score |
|---|---|
| 8-byte channel record as `u8 *` (`chan[7]`), or the store tested afterwards | 165 |
| the flag mask in a local | 785 |
| `Game **` local per arm | 1730 |
| the game pointer held in a local per arm | 2190 |
| the record pointer held in a local for the final flag too | 2230 |
| `*(Game **)0x03005F78` in place of the symbol | 2380 |
| parameters copied at entry | 2780 |
| the byte operand in a local, or the first record pointer in a local | 0 |

**Failed, not worth repeating**: nine edits of the raw-offset best (symbol, folded address steps, parameters used
directly, no cached pointers, ...) in all 512 combinations: never below 830 under old_agbcc. `prove_chain --families all`
from the best reached 620 there at its cap of 400.

One function; the table is controlled (each change alone from the exact C). Why each local costs so much was not traced.
