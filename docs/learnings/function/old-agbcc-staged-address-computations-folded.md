---
title: Address stages written from the listing move old_agbcc's registers; the folded expressions match together
kind: function
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-28
---

A 234-instruction GBA sound command (reads a command record, picks a channel, looks a track up in a song's offset
table and starts it). Its best was 720 under the project's agbcc after 31 attempts, and 15 under old_agbcc: three rows,
`adds r1, r1, r3; ldr r1, [r1]; adds r6, r1, r0` in the target, with `r2` and `r3` for `r1` in ours.

Those drafts gave each instruction of an address its own local. What matched is two plain expressions:

| edit, from the 15 | alone | with the other |
|---|---|---|
| offset table: `o = i << 2; q = (b + t) + o; r = b + *(s32 *)q;` -> `r = b + ((s32 *)(b + t))[i];` | 15 | 0 |
| record: `h = *(u8 **)(g + 0x118); q = h + k; n = i * 3; n2 = n << 2; v = *(u8 **)q; p = v + n2;` -> `p = *(u8 **)(*(u8 **)(g + 0x118) + 0x110) + i * 12;` | 165 | 0 |

The offset table's entry as a byte sum in one expression (`*(s32 *)(b + *(s32 *)b + i * 4)`) is exact too. Failed, with
the table folded: the record's outer pointer kept in a local (115), the scaled index kept in two locals (720), the
table's base kept in a local (270). Every one of 1,232 library children on the changed lines left the 15 as it was.

A rewrite from the listing with records for the global, the command and the channel (`&snd->song->channels[n]`) reached 0
at the second compile, the first at 1075 only because one local held both the table and the entry.

Hypothesis, not read in the compiler: the stages old_agbcc makes itself are temporaries it allocates per block, while
named locals live in the global allocation and take the low registers in another order.

decomp-repair rule: `thumb_staged_offset_entry_and_record_hop_folded` (PR 7814). Seen on one function.
