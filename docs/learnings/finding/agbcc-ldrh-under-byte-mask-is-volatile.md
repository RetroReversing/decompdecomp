---
title: agbcc: a halfword load kept under a 0xFF mask is a volatile read
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: observation
date: 2026-12-29
---

An 80-instruction GBA function sets a sound channel's volume through a table of register pointers and masks the old
register value: `ldrh r1, [r2]; movs r0, #0xff; ands r0, r1`. Every draft with `extern u16 *D[];` gave `ldrb r1, [r2]`
and no mask: agbcc and old_agbcc narrow a plain halfword read under `0xFF` to a byte load. Earlier attempts tried
halfword and word locals, the mask before and after the load, and stopped at 975 (agbcc), 1175 (old_agbcc).

The table holds hardware registers, so its type is `extern volatile u16 *D[];`, and a volatile access is never
narrowed. The qualifier alone looks like a dead end (1300 under old_agbcc, 1485 under agbcc). It pays off with two more
edits:

- the update in one expression, `*D[2] = (*D[2] & 0xFF) | (T[v] << 8);`, not a mask local and `|=`;
- the record pointer of each `if` arm its own value, not one local shared by both arms.

All three: 0 under old_agbcc, 50 (registers only) under agbcc. Without the volatile, the other two give 1485 and 1285.
With the volatile and the split pointer but the mask ladder kept, 60 and 245. Typed records with no pointer locals
(`D_03005F78->ch[i].vol`) gave the same 0 at the first compile. All scores are the app's judge.

**Rule.** `ldrh; movs #0xff; ands` in a target: make the pointee volatile first, then judge the plain spelling under
both compilers even when it scores worse. decomp-repair `thumb_register_table_volatile_masked_update` (#7882) makes the
three edits as one child. One function; not a controlled compiler test.
