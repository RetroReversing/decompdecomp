---
title: IDO 5.3 render setup matched from whole old GBI1 macro structure
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-31
---

A 145-instruction N64 render setup had a saved m2c-derived source at score 6755
under IDO 7.1 `-O2 -mips2`. Prior compiler diagnostics retained a raw packet
rewrite at 1355 under IDO 5.3 with the exact flags above. Its remaining differences
included constant scheduling and temporary register allocation near the opening
geometry packets, followed by register differences through the later commands.

The first whole typed candidate scored **0, byte-identical**, with the standalone
app judge under IDO 5.3 and those flags. It used the installed SDK's old GBI1 macro
structure for viewport, geometry mode, projection/modelview matrices, clipping,
perspective normalization and texture enable. The clipping branches each use the
SDK's four-command clip-ratio macro. `Gfx` keeps two unsigned 32-bit word fields
and the SDK's 64-bit alignment; the matrix and viewport types keep their genuine
sizes and fields. The matrix pool advances by one 64-byte matrix after the copy
and modelview command. All storage is external; no added padding locals or
scheduling scaffolding was used.

Before compiling, an instruction interpreter checked the owner's target bytes
against the ROM in place and ran the target together with its matched copy
callee. Fourteen runs covered both clipping branches, signed mode boundaries,
and two aligned pool/viewport pairs, reaching all 145 target instructions. Every
run produced eleven packets, advanced the display list by 88 bytes and the matrix
pool by 64 bytes, and copied all 64 matrix bytes. Independent Python expansion of
the verbatim installed SDK macros reproduced every packet word. These semantic
checks complement the exact byte judge; they do not replace it.

Earlier retained trials under the same IDO 5.3 flags scored 2190 for the raw draft,
1355 for a shared raw packet pointer with an inlined branch constant, and 2525
when `-g3` was added to that rewrite. An older note reported 1300 for stripped
source, but its precise source was not retained, so it is historical evidence
rather than a reproduced control. None of the retained prior trials used this
whole SDK macro structure. No variant grid or IDO 7.1 retry was needed after the
whole candidate's first exact IDO 5.3 compile.

This is verified evidence for one combined source/profile choice. It does not
isolate which type, macro scope, declaration or profile change caused the match,
identify a new repair family, establish a universal scheduling rule, or establish
the original source's identity. Using SDK command macros here does not classify
the game's render setup itself as an SDK routine. Game-derived C, assembly, ROM
bytes and detailed traces remain private and are not included in this entry.
