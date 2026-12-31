---
title: IDO three vector subtractions change scheduling when joined by commas
kind: finding
compiler: IDO 7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: controlled
date: 2026-12-31
---

Three consecutive component subtractions matched when their first two semicolons were replaced with commas.
In one 74-instruction N64 range-classification routine, that change alone lowered the linked byte-difference
score from 60 to 0 under a fixed IDO 7.1 profile. The source already had typed records and genuine three-float
local arrays; this result concerns the final expression grouping, rather than the earlier type reconstruction.

These generic schematics show the entire controlled edit, with plain distinct float arrays:

```c
delta[0] = left[0] - right[0];
delta[1] = left[1] - right[1];
delta[2] = left[2] - right[2];
```

```c
delta[0] = left[0] - right[0],
delta[1] = left[1] - right[1],
delta[2] = left[2] - right[2];
```

The source component order, operand order, arithmetic, declarations and later uses stayed unchanged. No extra
variable, temporary, cast, padding, volatile qualifier or reassociation was introduced. A comma expression
sequences these assignments; this is not a suggestion to reorder the vector components by hand.

The score-60 diff had seven differing rendered instruction positions: five operand and two register
differences. The separate statements loaded one second-component operand before the third-component operands
and computed the second component before the third. The target's remaining loads and subtractions used the
other order. The comma form matched the target's `lwc1`, `sub.s` and `swc1` ordering and all 74 instructions.
This describes the observed generated code; no compiler pass, allocator implementation or intermediate
representation was inspected, so the cause of the scheduling change is unproven.

Full fixed profile: IDO 7.1
`-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`.
A later independent repair check compiled the retained semicolon source at 60 and the actual JSON-generated
comma child at 0, byte-identical. That generated child was text-identical to the retained exact source. The app
had separately verified and saved the exact source/profile pair. No other compiler profile was tested for this
isolated semicolon/comma pair.

Earlier source experiments are context, not ablations of this final edit: using a named three-member vector
record in place of the real local arrays scored 3975; reversing an earlier vector addition's operand order
scored 180, versus 60 for its canonical order. Those candidates changed other source details and do not show
that commas repair every vector representation. Keep the typed array reconstruction when retesting the final
source grouping.

The existing midpoint-specific rule emitted no child for this input when invoked explicitly with its required
assembly gate; it still emitted its original synthetic midpoint case. The new JSON file
`comma_array_vector_subtract` extends the same `m2c_comma_midpoint_distance_frame_vector` family, leaving that
older rule unchanged ([repair PR #8691](https://github.com/RetroReversing/decomp-repair/pull/8691)). Its 34 made-up
fixture cases and original-rule controls passed. Those fixtures check candidate selection; they are distinct
from the private original-compiler 60-to-0 comparison. Unknown header macros and alias provenance remain limits
of the candidate generator, whose output must be judged before application.

Related workflow: [retest canonical source after profile changes](ido-retest-canonical-source-after-profile-change.md).
Private paired C, source hashes and complete judge reports are retained outside the repository. No private
function source, extracted assembly or ROM bytes are included here.
