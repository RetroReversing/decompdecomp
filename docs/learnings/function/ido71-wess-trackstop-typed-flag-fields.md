---
title: IDO 7.1 WESS trackstop matches with native flag fields and typed sequence state
kind: function
compiler: ido-7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-31
---

A 20-instruction N64 WESS runtime routine reached byte-identical output on the first
compile of its complete typed reconstruction. The app then saved that exact source,
header and profile together. An independent coordinator reread confirmed matched
score 0, all **20 instruction rows equal**, and identical full best/matched source
SHA-256 `2874da936650d72c1d5d8fe23f89700feb3ce25e11d4d81f49063e85c19c374e`.

The exact profile was:

```text
ido-7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
```

The public counterpart is `trackstop` in
[DOOM64-RE wessapip.c, lines 27–37](https://github.com/Erick194/DOOM64-RE/blob/205d765a8e1fa129899cc8be9558358f3a8c6c76/doom64/wessapip.c#L27),
with the record members and flag meanings in
[wessarc.h](https://github.com/Erick194/DOOM64-RE/blob/205d765a8e1fa129899cc8be9558358f3a8c6c76/doom64/wessarc.h#L252).
This is a public reconstruction of WESS, not proof of Quake's original SDK header or
source text. It identifies the routine's state transition: if the track is not stopped,
mark it muted and stopped, decrement the unsigned playing-track count, and mark the
sequence stopped when the resulting count is zero. No music or sample content is
involved in this control-state routine.

Native evidence establishes the consumed layout and operation order:

- The first argument's leading word is loaded, shifted left by three, and tested by a
  sign branch. On this big-endian target that tests STOPPED in the leading byte.
- Two separate byte updates set MUTE and then STOPPED, preserving the other bits.
  The adjacent already-matched start routine uses the opposite transitions with the
  same word predicate and two byte stores; its matched source uses unsigned bitfields.
- The second argument's byte at offset 5 is decremented, truncated to a byte and
  tested. One becomes zero and clears play mode at offset 1; zero wraps to 255 and
  leaves play mode unchanged. A stopped track returns without any write.
- Both actual callers explicitly set the two pointer arguments, use 80-byte track
  records and 24-byte sequence records, and ignore a return value. The native routine
  makes no calls and produces no return value, consistent with the public `void` ABI.

The canonical source expresses the eight genuine flag meanings as unsigned one-bit
members, followed by the real eight-bit header IDs, and uses named sequence members.
The public records' remaining real members are retained. These are neither filler
fields nor additional storage objects. The tested function proves the accesses it
consumes; it does not independently verify every unaccessed member or identify the
original record declaration. In particular, native word reads plus byte writes do
not by themselves establish a universal bitfield representation.

The saved partial source used a word mask, raw byte casts, two temporary bytes and
a volatile store. Its persisted profile was IDO 7.1/MIPS2; the fresh app baseline
recheck scored **360**. Two historical notes reported **60** for that source under
the full MIPS1 profile, but that pair was not recompiled for a new controlled baseline.
The new typed source under the exact MIPS1 flags above scored **0** locally, in a fresh
app diagnostic and on ordinary publication. Thus this is **combined source/profile
evidence**, not an isolated 360 → 0 bitfield edit or proof that removing volatile
alone fixes the function.

The actual retained ELF is 1,368 bytes, SHA-256
`7addf7a68159d7bad00bdf4ae2cfe481769a17ee6e2a7609921cb460b4ff9f1c`.
Its bounded 80-byte function was also compared directly with all 80 native target
bytes and agreed without normalization. It defines no data object and contains no
relocations. No fabricated padding, word overlay, extra arguments, new globals or
qualifier/type grid was used. The complete source, header, ELF and byte comparison
remain private.

Earlier whole-public-source scanning found no eligible exact hits. A separate earlier
control changing four header bytes into four eight-bit bitfields left the public
start routine's generated code unchanged under IDO 5.3. Neither experiment tested
this native-backed individual-flag reconstruction under IDO 7.1, and neither should
be relabeled as an ablation of the present match.

Read this beside the existing
[WESS header-view and dispatch-domain case](ido-wess-engine-table-domains-and-header-bitfield-view.md)
and [IDO byte-bitfield selector finding](../finding/ido-byte-bitfield-selector.md).
The former concerns another function's header view and separate callback domains;
the latter concerns a byte aggregate passed by value. This case concerns two record
pointers, a word-sized predicate and independent byte updates. It adds one verified
function without replacing those findings with a compiler-wide rule.

A bounded offline registry audit from the actual partial source, header, target
assembly and full MIPS1 flags emitted **62 proposals**, none from a bitfield family.
Those proposals were not game-compiled. Related existing families include
`field_rmw_bitfield`, `byte_mask_bitfield` and `word_flag_store_and_member_flags`.
Request `1798728290-6851` asks whether complete caller/type evidence should reach an
existing family before a new rewrite is considered. It was queued with `--anyway`,
without compiler preflight. Regex alone cannot prove record ownership, effective-type
safety, all parameter uses or macro context; no broad cast-to-bitfield or volatile
removal rule was shipped from this combined match.
