---
title: Native graphics submission needs the game task context
kind: function
compiler: IDO 5.3 -O2 -g0 -mips1 -32 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-31
---

The native graphics submission helper (`gfxSubmitTask`, 89 instructions) is
now a verified saved match.

The native reference is [jnmartin84/quake-64 at commit
6951f2455d0c70eb6bb5527851bfb13ebafe952a](https://github.com/jnmartin84/quake-64/tree/6951f2455d0c70eb6bb5527851bfb13ebafe952a).
Its target-image correspondence was independently verified before these source
controls. The reference cache was read only: no build, tool installation or
reference-file change was performed. This entry contains no game C,
instruction listing or ROM bytes.

The counterpart is `I_FlushGfx` in `src/i_main.c`, not `I_DrawFrame`. The game
record in `include/model.h` and the full authored body were retained with known
symbol mappings. The context includes the complete 64-byte game task record,
its `Gfx` data pointer, and the actual three-row graphics, vertex and matrix
pools and cursor types. It is not just an interchangeable generic SDK task view.

Exact matching profile, including the reference context's two extra flags:

`ido-5.3 -O2 -g0 -mips1 -32 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

## Preserve the native task and ownership protocol

The routine finishes the current command list with authentic old-GBI macros,
sets the real task fields, sends the task and receives a returned task before
resetting the working cursors. The native producer places actual pointers to
three task-pool entries on the queue. That protocol restricts the received task
index to zero through two before existing pool rows are selected.

The donor body uses the game's task type, its integer address-difference
expression for command bytes, and same-array task-pointer subtraction for the
row index. The real pool extents and strides were checked against the native
catalog and consumers: eight-byte graphics commands, 16-byte vertices and
64-byte matrices. The vertex and matrix cursors are supported by native vertex
commands, matrix-conversion calls and their element-count checks, not names
alone. There is no new global storage or invented ownership.

Earlier complete reconstructions had reached 130 with an SDK task union,
64-bit-word data pointer and byte-pointer command difference. All operations
and order matched, but index allocation rotated subsequent temporaries. A
cohort using authentic vertex/matrix pool types alone tied 130 with identical
code. Those controls were read before the new donor context was measured.

The complete native donor body and game-record context under the exact profile
above scored zero on its first compile. This combines record representation,
pointer types, expressions, source structure and profile context. It does not
isolate one field or claim that adding `-g0` or `-32` alone fixes the old source.
No alias trick, assembly, padding, volatile qualifier, extra argument, object
proliferation or uninitialized value was used.

## Saved verification and applicability

An independent ordinary judge confirmed zero. Exact trial
`ab495c2a0e9a00e2d04e` was applied by trial ID; the ordinary save rechecked the
source, header and full flags together. Read-only checks confirmed both source
digests and compiler snapshot, and an independent saved-diff reread confirmed
all 89 rows equal. The claim and owned holder were released and removed.

The equivalence domain includes the initialized task ownership and returned-
queue-pointer protocol. It does not establish behavior for arbitrary forged
pointers or out-of-range task indices. The measurement proves this complete
source/context, not an original-spelling or universal alias-analysis claim.

Existing SDK macro/type reconstruction and assignment-order families can help
individual earlier steps, but no source-only repair is claimed to infer the
game task record or ownership protocol. Reuse of this approach requires the
actual native record, pool dimensions, helper ABI and complete authored body;
field width alone is insufficient to substitute a different task abstraction.
