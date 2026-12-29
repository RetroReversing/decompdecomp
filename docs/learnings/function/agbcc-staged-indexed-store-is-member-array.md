---
title: An address staged in one pointer is a member array, and that frees a low register (old_agbcc)
kind: function
compiler: old_agbcc -mthumb-interwork -O2
evidence: controlled
date: 2026-12-29
---

A 76-instruction GBA thumb function that resets one channel of a work record: two indexed stores to member arrays, an
8-byte record, then a 36-byte record cleared halfword by halfword. The target keeps the fourth parameter in `r9`
(`mov r9, r3`, `mov r6, r9` before its `strb`) and builds each address in `r0` with the shifted index in `r2`; the
saved best kept it in `r6`, so the pushes, the stack argument's offset and 39 register rows differed (1135).

The draft built every address in one pointer: `off = i << 2; p = base; p = p + 0x10; p = p + off; *(s32 *)p = 0;`.
Written as the member array (`w->unk10[i] = 0;`), 1135 -> 170; with the 8-byte record's pointer a local of its own and
its offset in the sum, 0. The typed plain rewrite was 200 at the first compile and 0 once the byte argument's cast stood
at the call (`f((u8)arg2, arg0)`, the parameter `s32`), not in the parameter's type.

Failed: the same sums as one byte-pointer expression, `*(s32 *)(base + 0x10 + off)` (1835), so what matters is the array
reference, not the missing steps; the record's own pointer alone (1360); the global by symbol in the draft (1535); and
about 45 spellings by smaller models of the parameter that sat in the wrong register, none below 1135. That parameter
was never the cause.

From the saved best: decomp-repair `thumb_staged_indexed_store_member_array` then `thumb_reused_record_pointer_own_local`
(#7897), 1135 -> 170 -> 0.

One function; the scores are controlled (isolated judge, 0 confirmed by the app).
