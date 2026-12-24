---
title: SN GCC 2.8.1 slot menu builder: the dropped call result, inline empty test and count-indexed records
kind: function
compiler: sn-n64-281
evidence: verified
date: 2026-12-24
---

A 117-instruction N64 list-menu builder (`sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`),
saved best 1035, matched at 0 with the app's judge.

The draft stored the wrong value: one arm of an `if`/`else` set a local nothing read to a call's result and the other
arm's local was stored. The source is one store of a conditional value, `items[count].text = record->busy ?
f(..) + 2 : table[record->type].name;`, so both arms meet in `$v0` and the address is taken before the call.
That edit alone: 1035 -> 805.

The other edits, together:
- `items[count].member` on a typed record array, not a byte cursor stepped by 0x10;
- `while (1) { if (i >= 6) break; ...; if (!slotEmpty(record)) { ...; count++; } i++; }`;
- the test as `static __inline__ s32 slotEmpty(R *r) { return r->a == 0 && r->b == 0; }`, which gives the
  `v1 = 0; if (a == 0) v1 = b == 0;` shape;
- no local copy of the menu parameter and no local holding the table's address.

Failed: `if (empty) { i++; continue; }` is exact only as the negated form above; `if (empty) i++; else {...; i++;}`
scores 400 (`beqz; j` where the target has `bnel`). The record-array edit alone scored 4080 on the draft, the loop
rewrite alone 2248: each is worse alone.

This is one function; the dropped-result rewrite is a JSON rule (`arm_value_left_in_unread_local_ternary`).
