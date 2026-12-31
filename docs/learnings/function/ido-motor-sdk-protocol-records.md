---
title: IDO motor packet matches the complete SDK body and records
kind: function
compiler: ido-5.3 -O1 -mips2
evidence: verified
date: 2026-12-31
---

A 95-instruction controller motor-packet builder matched the pinned libultra
pre-J `_MakeMotorData` counterpart on the first compile of its complete SDK
body and genuine protocol records. The local byte judge returned 0, an
independent verification agreed on all 95 rows, and the app saved the match at
score 0. The previous saved draft scored 4597 under its own settings.

The exact profile was `ido-5.3 -O1 -mips2 -G 0 -non_shared -Xcpluscomm
-Wab,-r4300_mul -woff 649,838,712`. No compiler operations followed the local
exact result before independent verification and the ordinary save.

The source was the pre-J branch of `src/io/motor.c` in the pinned
`ultralib-source` tree, with protocol declarations from
`include/PRinternal/controller.h`. The complete function body was retained;
only its static linkage was removed to expose the standalone target entry.
The native accesses confirmed the actual SDK contracts:

- The PIF buffer is 64 bytes: fifteen 32-bit RAM words followed by a 32-bit
  status at offset 60. The native clears those fifteen words and stores the
  execution status as a word.
- The pre-J command record has four byte fields, a 16-bit address at offset 4,
  32 data bytes at offset 6, and a data-CRC byte at offset 38. Its natural
  two-byte alignment gives a size of 40 bytes. The native unaligned aggregate
  stores copy that size through a byte cursor. The final alignment byte is
  implicit SDK struct padding; no explicit padding member or invented value
  was added.
- The routine uses all four genuine arguments: channel, 16-bit address, input
  bytes and PIF buffer. The address-CRC helper returns an unsigned byte and
  takes the 16-bit address. No stale arguments or volatile qualifiers were
  needed.

The modern pinned header decorates the PIF type with a GCC alignment
attribute. The standalone IDO declaration retained the genuine members and
layout without that compiler-specific annotation; it allocated no local PIF
object. The byte cursor and native unaligned packet copy agree.

Earlier history included failed named-donor preprocessing attempts and a
retained score-40 source/profile pair. That source was SDK-shaped but included
an explicit padding member; the saved draft also carried volatile pointers
and counters. These differ from the exact candidate in several respects.
This result therefore verifies the combined SDK source, declarations and
profile, and does **not** establish that removing padding alone caused the
improvement. There was no padding-only control or isolated compiler-pass
experiment.

For a recognized SDK C routine, recover its complete body and record ABI
before tuning an opaque draft. SDK identity and protocol widths require
context; they cannot safely be invented by a generic text rewrite. The old
donor-preparation failures suggest a separate importer investigation, but
this match did not exercise that pipeline or prove an importer fix. No game C
or ROM bytes are included here.
