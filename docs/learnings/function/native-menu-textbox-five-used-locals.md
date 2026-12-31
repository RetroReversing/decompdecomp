---
title: Native menu text box retains five genuine local roles
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-31
---

The native three-row menu text-box helper (`drawMenuFrame`, 69 instructions)
is now a verified saved match.

The native reference is [jnmartin84/quake-64 at commit
6951f2455d0c70eb6bb5527851bfb13ebafe952a](https://github.com/jnmartin84/quake-64/tree/6951f2455d0c70eb6bb5527851bfb13ebafe952a).
Its target-image correspondence was independently verified before these source
controls. The reference cache was read only: no build, tool installation or
reference-file change was performed. This entry contains no game C,
instruction listing or ROM bytes.

The exact counterpart is `M_DrawTextBox` in `src/m_main.c`, rather than a desktop
analogue. Its complete body declares five genuinely used local roles, in order:
outer row, inner pair counter, tile base, horizontal cursor and vertical cursor.
Their initialization and updates were retained as written. Only the three known
function symbols were mapped to the project's names.

Exact matching profile:

`ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

## Complete native body closes a two-offset frontier

The previous valid source scored two under both normal IDO 7.1 and 5.3 MIPS1.
It used an additional retained original-x local and register qualifiers, a
different declaration order, a different outer-loop comparison spelling, and
placed tile/vertical updates in the loop step. Its operations, registers and
frame matched; a hoisted row-start temporary used `sp+0x40` where the target
used `sp+0x44` for one store and one reload. Adding storage to reach that home
would not have established the native source roles.

The authenticated native body preserves the five original used locals, the
complete loop structure, and the tile/vertical updates at the body tail. It
scored zero on its first normal IDO 5.3 control. The target frame remains
`0x68`, and both row-start home accesses now match. No extra local, padding,
qualifier, object or compiler workaround was introduced. The reference build's
additional `-g0` and `-32` flags were not needed for this exact result.

This combined donor-body control does not isolate declaration order as the
cause. The old source and the donor differ in several valid structural choices;
none of them should be manufactured independently merely to move a stack slot.

## Numeric calls, saved evidence and limits

The reference header declares the character helper with four signed integer
arguments and a signed integer result; the graphics-capacity check returns a
signed integer with no arguments. This caller discards both results. The
arguments are numeric position, tile and color values. The caller contains no
SDK packet object or hidden fifth argument to reconstruct.

An independent ordinary judge verified the frozen zero. Exact trial
`ae18b8f5ebf75d712bb3` was applied by trial ID and the ordinary save recompiled
the source/profile pair. Read-only verification confirmed both source digests,
header and full compiler snapshot. An independent saved-diff reread confirmed
all 69 rows equal. The owned claim and batch holder were cleared.

This is one complete authenticated native-source match, not an isolated compiler
allocation rule. Existing declaration and loop-normalization families are
possible partial coverage; they were not shown to generate the complete donor
cohort. The precise remaining automation need is recognizing and adapting the
correct native counterpart and its helper contract before exact judging, rather
than introducing unused roles to satisfy a frame offset.
