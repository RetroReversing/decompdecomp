---
title: Native hunk ownership and allocator-backed cache header
kind: function
compiler: IDO 5.3 -O2 -mips1 (complete per-function flags below)
evidence: verified
date: 2026-12-31
---

The complete community native-reference cohorts below come from
[jnmartin84/quake-64, pinned commit 6951f2455d0c70eb6bb5527851bfb13ebafe952a](https://github.com/jnmartin84/quake-64/tree/6951f2455d0c70eb6bb5527851bfb13ebafe952a).
Target-image correspondence was independently verified. Community source is not
proof of the original author's C. No game C, instruction listing, ROM words or
audio content is included here. The reference cache remained read only.

Each final source/profile was independently normal-judged, recorded by exact
compiler-experiment trial and saved by trial ID. Read-only checks verified both
source hashes, shared header and compiler snapshot; independent saved-diff
rereads verified every instruction row. Claims and the owned batch holder were
released and removed. Whole-context matches do not isolate a single flag,
declaration or compiler-pass cause.

Both memory helpers use IDO 5.3 with exactly:

`-O2 -g0 -mips1 -32 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

| Function | Exact trial |
| --- | --- |
| `func_8003BC10` | `ec0dc2740924e2f9a2c3` |
| `func_8003BE50` | `0562aa3054c04cbcd559` |

## High-hunk release: ownership is a native source fact

The nine-instruction `func_8003BC10` counterpart is `Hunk_FreeHigh` in
`src/zone.c`. Its byte-count parameter receives the real alignment adjustment,
then the integer high-used count is reduced. The native reference translation
unit owns that counter alongside hunk state; contiguity or a sole writer alone
would not establish ownership. Only the referenced genuine definition is
retained, not unrelated keepalive globals. No new local, pointer conversion,
artificial header or padding was introduced. Normal valid allocation sizes are
the domain; a whole-domain signed-overflow identity is not claimed.

## Cache unlink: allocator evidence establishes 48 bytes

`func_8003BE50` matches the native LRU-unlink body and actual cache record.
Unlink itself accesses link fields and cannot establish the complete header
extent. Independent native consumers establish the missing interval:

- Movement copies payload from old header plus 48 to new header plus 48, using
  recorded size minus 48, then publishes the new payload through the user handle.
- All three allocation paths clear 48 header bytes before filling their fields.
- Free subtracts 48 from the payload pointer to recover the header.
- General allocation reserves the header and alignment allowance and publishes
  the pointer at header plus 48.

These conversions agree with the community `cache_system_t`, including its last
eight header bytes. The old 40-byte partial record omitted a real initialized
interval. Retaining that donor interval adds no stack padding or new object.
Unlink alone does not prove the original names of unread bytes. This is the
complete record/body context, not an isolated field-size compiler rule.

Existing type, source-order, SDK and storage-role families can cover individual
earlier steps; no generated-child success is claimed for these complete cohorts.
The contextual gap is authenticating the native counterpart and actual object
ownership, bounds and API before judging. No rule should add unused storage,
guess a callback signature from width, or infer BSS contents from ROM data.
