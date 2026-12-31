---
title: IDO native GL edge loader matches after placing its two used declarations
kind: function
compiler: IDO 5.3 -O2 -mips1
evidence: verified
date: 2026-12-31
---

A private 79-instruction model-edge loader is saved and independently verified
exact. A complete canonical source reached **2**; the controlled **2 -> 0**
change places the existing input-byte-length declaration before the existing
low-hunk-mark declaration. Both remain genuinely used and retain their types.
No game C, assembly, ROM bytes or assets are included here.

The public counterpart is `Mod_LoadEdges` in
[official Quake gl_model.c](https://github.com/id-Software/Quake/blob/master/WinQuake/gl_model.c).
Its input/output pointers, signed integer loop index and count, and natural
`for` loop were retained. The native adaptation reads a resource into temporary
storage, converts both vertex indices, copies the low-hunk result into a
high-hunk allocation, releases the low mark, and publishes the final pointer.
The order follows actual native calls; no staging helper or replacement
allocator was introduced.

The complete audited native GL model has size **0x170**, a 16-byte name and no
flags word at the location a different model layout would insert one. Its edge
count and pointer are at **0x80/0x84**. The native disk and output edges are both
**four bytes**, containing two unsigned 16-bit vertex numbers. Public
[bspfile.h](https://github.com/id-Software/Quake/blob/master/WinQuake/bspfile.h)
provides the disk pair; public
[gl_model.h](https://github.com/id-Software/Quake/blob/master/WinQuake/gl_model.h)
also contains a cached-edge member in its memory record. Native allocation
sizes, loads/stores and four-byte pointer strides exclude that extra member.
The native layout was used rather than importing the public record's size.

Actual callee bodies establish the signed 16-bit byte-swap contract, allocation
pointer results, resource read destination and mode, memory-copy argument order,
and signed hunk mark. The native halfword argument conversions and output
stores preserve vertex bits. The implementation retains the extra output edge
in both allocation sizes. Its count and size reasoning applies to valid native
resource/hunk bounds, not malformed lengths, exhausted storage or arbitrary
out-of-range resource indices. Existing opaque record spans describe actual
unexamined fields, not allocation padding or new storage.

Four sequential local judgments used full replacement flags:

```text
-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
```

| Source/profile control | Score |
| --- | ---: |
| Complete native GL model, four-byte edges and public loop, IDO 5.3 | 2 |
| Same source, IDO 5.3 with `-g3` added | 632 |
| Same source, normal IDO 7.1 | 2 |
| Only the two used declarations reordered, normal IDO 5.3 | 0 |

At 2, all opcodes, registers, order and frame size agreed. Only the real
checkpoint spill and reload used stack offset **0x34** instead of **0x30**.
The exact source keeps the public pointer and loop-local groups, then declares
the native input length and checkpoint in their order of first use. Statements,
operations and types are unchanged; no dummy local, qualifier, fake formal,
alias or padding is added. This is one measured declaration-placement effect,
not recovery of original declarations or a universal stack-allocation rule.
No compiler-pass diagnosis was performed.

The complete canonical score-2 source SHA-256 is
`599f8bef00311c375dfee7f0194443b6a3e78a22ba185ad79991fafd792d2dad`.
The exact source SHA-256 is
`82b173ecfdc017f31fb523d739f0d482548544ccce48ddef1f4837285b4c688e`.
The earlier typed reconstruction's 1744 score is historical context, not an
isolated control: the new canonical source combines model, record, loop and
size-expression evidence, whose individual effects were not measured.
Compiler work stopped at the first 0. Subsequent publication and independent
saved verification confirmed matched 0, all 79 rows equal and the exact source
hash; the batch owner's supported revocation and cleanup completed.
