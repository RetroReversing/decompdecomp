---
title: IDO 5.3 WESS stop sweep preserves the native budget and a word counter's low-byte load
kind: function
compiler: ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-31
---

The 123-instruction `recordSweep` stop-all executor reached local byte equality on
the first compile of its complete native-adapted public counterpart. Ordinary
publication saved the exact source, header and profile together. A coordinator
independently reread matched score 0, all **123 rows equal**, and both full source
hashes `d1af2afb9d0b49a8c887e9760024e2f8b352d195835dd0afbabf9525dda7559c`.

The exact profile was:

```text
ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
```

The public counterpart is `queue_wess_seq_stopall` in
[DOOM64-RE wessapi.c, line 1252](https://github.com/Erick194/DOOM64-RE/blob/205d765a8e1fa129899cc8be9558358f3a8c6c76/doom64/wessapi.c#L1252).
This is a WESS reconstruction, not proof of Quake's original SDK declarations.
Both actual callers establish the two-word interface: a release-enable value and
milliseconds. One passes two zeros; the other passes literal one and a word read
from the deferred queue. Neither consumes a return value.

The full public used-local roles were kept: two unsigned-byte outer budgets,
sequence and track pointers, an unsigned index cursor, two word inner budgets,
the saved release value and both used parameter copies. Native field accesses
establish 24-byte sequence and 80-byte track strides, the track patch type at 16, and the manager's actual
count/table members. The callback is driver slot 5 with one track pointer; the
real readiness, lock and release-time getter/setter ABIs were checked. A saved
release value is restored only on the same conditional path that initializes it.
There are no invented padding arrays, unused locals or extra call arguments.

One public/native difference must survive reconstruction: the public code decrements
its outer active budget for every active sequence. **The native decrements it only
after ACTIVE and STOP are both true and that sequence's track processing finishes.**
An active entry without STOP skips that decrement. The exact source preserves this
native placement while retaining callback order, manager reloads and the conditional
release-time save/set/restore behavior.

The byte load at `0x8006F647` is also a real word conversion, not a separate invented
byte global. The matched `recordScanLimit` word is based at `0x8006F644`; the neighboring
sequence-type query reads it as a word, and the public
[WESS declaration is int](https://github.com/Erick194/DOOM64-RE/blob/205d765a8e1fa129899cc8be9558358f3a8c6c76/doom64/wessarc.h#L388).
The canonical assigns that genuine word to an unsigned-byte budget. On this
big-endian target its low eight bits occupy base plus three. The **actual emitted
ELF** retains a LO16 relocation against `recordScanLimit` with addend **3**, producing
the native F647 byte address through normal linking. No value was guessed, made
immutable or replaced by a constant. A generated interior byte label does not prove
an original object boundary or declared size.

The historical opaque source scored 3279 under its persisted IDO 7.1/MIPS2 profile.
A real retained IDO 5.3/MIPS1 diagnostic, without the warning-suppression suffix
above, already had score **8**, all stack rows:
frame `0x50` instead of `0x60`, byte budget `sp+0x4E` instead of `sp+0x5E`, and the
first argument home lower by `0x10`. Register-save homes and the saved release value
agreed. The complete canonical now matches the native frame without filler storage.
These are combined source/layout/local-role/profile results, not an isolated claim
that either parameter copy or a specific declaration caused the frame change.
No declaration/type grid or further control followed the first exact compile.

The retained ELF is 2,468 bytes, SHA-256
`5f52c71ce45c3b96fd35f4d48f0c4fe2a9e05d3fa0b803a1738fc8e23dbba047`.
Its function is 492 bytes, with no defined data objects and twelve ordinary external
relocations. Strict linked byte/data equality established the match. Source, object
and complete diffs remain private. Read this beside the existing
[WESS dispatch-domain case](ido-wess-engine-table-domains-and-header-bitfield-view.md)
and [sequence-type query](ido71-wess-sequence-type-counter-native-field.md): public
source provides roles, while actual consumed fields, callback domains and branch
placement decide a faithful reconstruction. This entry records one verified match,
not original source identity or a general automatic rewrite.
