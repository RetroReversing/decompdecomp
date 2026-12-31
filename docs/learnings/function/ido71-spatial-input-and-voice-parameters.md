---
title: IDO 7.1 spatial wrapper uses two distinct input records
kind: function
compiler: IDO 7.1 -O2 -mips1
evidence: verified
date: 2026-12-31
---

**Saved and independently verified.** Quake's `func_8003B168` matches all 53 native instruction rows under IDO 7.1 with:

`-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

The inherited saved score was 1094. The first complete, native-adapted typed rewrite scored 0, with ordinary linking/data checks; a separate coordinator reproduced exactness. A fresh app trial and one ordinary suggestion then saved the exact source, header and function-specific profile. Root independently checked the saved score 0 and all 53 equal rows. The malformed source was not freshly judged as a baseline, and no individual edit was isolated: this is one verified combined reconstruction, not a per-edit causal or compiler-pass claim.

- Source SHA-256: `2baf43f73ade9cc5fc419c39a5912d2a8bf42a716d5a90148541daf384147c8a`.
- Saved header SHA-256: `0b6af21b846a713f276f53a802682475e3e3c119fafce9f29b6ce40901224b43`.
- Exact app trial: `9193f6bf21e4c15168c3`.

No game C, ROM bytes or assets are included here. Field labels describe observed roles; they are not recovered original names.

## Recover the call inputs before changing allocation

Three native callers establish all five arguments: a mode/index, slot, three-float origin pointer, volume and signed integer distance. The fifth argument comes from the first outgoing stack-argument home; the wrapper loads it at `sp+0x58` in its `0x48` frame. One caller supplies distance 1 explicitly; another forwards its own distance argument after computing an origin vector. No unused or stale argument was added.

The old draft merged unrelated stack regions into one artificial record and omitted a required store of the incoming volume at `sp+0x30`. Complete native callee reads instead establish two distinct records:

| Record | Extent | Native fields relevant to its layout |
| --- | --- | --- |
| Spatial input, based at `sp+0x2C` | 24 bytes | Prefix word at +0; signed volume at +4; float attenuation at +8; origin floats at +0xC, +0x10 and +0x14. |
| Voice parameters, based at `sp+0x18` | 20 bytes | Flags at +0; bytes +4/+5; signed halfwords +6/+8; bytes +0xA/+0xB; unsigned halfword +0xC; word +0x10. |

The rewrite restores the actual volume store into the spatial input, keeps pan separately at `sp+0x44`, and uses the two real record extents. The final voice-parameter word is independently read by the downstream consumer under another flag, so the 20-byte extent is not guessed from frame size. Natural C alignment accounts for the gap before that word; no explicit padding member or unused local was introduced.

The divisor at native address `0x80074E40` was read from the user's local ROM and is the actual double **1000.0**. Distance is converted from signed integer to double, divided by that literal, then converted to float. A real literal replaces the draft's constant extern; no fabricated pool or alignment workaround is involved.

## Prove defined fields and their lifetime through the consumers

The complete spatializer reads only offsets +4 through +0x14. It does not read the prefix word, copy the whole input, or retain its address. Its nested normalization helper receives a separately initialized delta vector. The prefix preserves the broader native record layout, rather than supplying arbitrary frame padding; it can remain unwritten because no value is consumed from it.

The second record is passed through the matched allocator wrapper's existing 32-bit carrier parameter, then through the allocator's fifth argument to the native parameter consumer. The N64 pointer/carrier conversion preserves that established ABI; no callee signature or argument count was invented.

Flags 3 enable only the initialized volume/pan bytes at offsets +4/+5. Complete consumer control flow proves that all other optional fields are behind inactive flags. The allocator may invoke the consumer repeatedly, but does so synchronously while this caller's frame is alive. It does not retain the parameter pointer for deferred use; neither it nor the consumer copies unread record bytes. Later helpers receive derived voice fields, not this stack record. Therefore the inactive fields require no fabricated initialization and cause no uninitialized read.

Mode 1 bypasses spatialization and sets pan 64; other modes return early for zero adjusted volume. Those branches, both record layouts, the real literal and all field stores were verified together in the first typed test. The reusable lesson is to recover pointed-to object boundaries and flag-dependent reads from callers and callees before tuning stack homes. A broad stack-offset rewrite cannot prove those contracts, and this result does not establish a generic repair in isolation.
