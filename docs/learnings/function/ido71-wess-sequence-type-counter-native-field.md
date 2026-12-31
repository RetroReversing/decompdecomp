---
title: IDO 7.1 WESS sequence-type count needs the native word field and real helper ABI
kind: function
compiler: ido-7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-31
---

A 46-instruction N64 WESS query reached local byte equality on the first compile of
its complete native-adapted public counterpart. A fresh app diagnostic and ordinary
publication then saved the source, header and profile together. The coordinator
independently reread matched score 0, all **46 instruction rows equal**, and both full
saved source hashes:
`94faf7747512aa31f0b444a2b0e81eea54ea920f88447d3c8bb29bedfcea00a8`.

The exact profile was:

```text
ido-7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
```

The public identity is `wess_get_seq_type_active` in
[DOOM64-RE wessapit.c, line 540](https://github.com/Erick194/DOOM64-RE/blob/205d765a8e1fa129899cc8be9558358f3a8c6c76/doom64/wessapit.c#L540).
That project is a reconstruction, not proof of Quake's original source declarations.
The routine counts active sequences whose **type word at offset 8** equals its input.
The saved look-alike instead compared the sequence-number halfword at offset 2.
These fields are distinct: the signed number proven on neighboring helpers does
not determine this routine's comparison type or offset.

The native target independently establishes a 24-byte sequence stride, the active
predicate in the leading word, the type-word load, and master-state accesses to the
active-count byte at offset 4 and sequence-table pointer at offset 24. The typed
reconstruction uses those actual members and genuine public header roles, with no
padding arrays or raw field casts. Only consumed accesses are established by this
function; the original complete header identity remains unknown.

The helper ABI also needed correction. The public readiness prototype and matched
native callee take no arguments. Both native lock helpers initialize any argument
register they use from their own state before consuming it. Register values left
live around those calls are therefore not extra arguments. The reconstruction keeps
the input type across the calls and returns the computed word count; it does not
preserve the saved candidate's extra readiness formal or old drafts' four lock-release
arguments. No direct native callers of this query were found, so caller evidence for
its public signature is not invented.

The complete public local roles are retained: scan limit, remaining active count,
sequence pointer, result count and preserved input type. The narrow public scan
counters are adapted to native word operations; the target has no repeated byte
truncation. Its zero-active and zero-limit exits, inactive-entry traversal, active
count exhaustion and single unlock are preserved. The artificial unused three-word
array in the saved look-alike is absent. The target frame and result home match
without replacement padding.

The fresh prepublication baseline rechecked the saved source at **1230** under its
persisted IDO 7.1/MIPS2 profile. Ten historical attempts and three profile notes did
not contain this complete correct counterpart; their scores are not isolated controls
for the final reconstruction. The new source under MIPS1 scored **0**. This is combined
source/layout/ABI/profile evidence, not a claim that one field, one local or the
profile change alone caused 1230 → 0. No spelling or declaration grid followed the
first exact compile.

The retained 1,948-byte ELF has SHA-256
`5bacc7e257058f1e57396ec8f1bd6067a4b7d25449277200ad0310cfd1ae35a0`.
Its function is 184 bytes, with no defined data objects and seven legitimate external
relocations covering three calls and two globals. Normal strict linking established
byte equality; the unlinked object was not described as directly equal to ROM bytes.
The private source, object and full diff remain preserved. This complements the
[active sequence-number listing case](ido-wess-active-sequence-list-native-layout.md)
and [typed track-stop case](ido71-wess-trackstop-typed-flag-fields.md); it supplies one
verified semantic reconstruction, not an isolated automatic-repair regression or a
new broad cast-removal rule.
