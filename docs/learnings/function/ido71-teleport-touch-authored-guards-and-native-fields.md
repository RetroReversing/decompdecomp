---
title: IDO 7.1 teleport touch with authored guards and native entity fields
kind: function
compiler: ido-7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-31
---

A native 160-instruction trigger callback corresponds to `teleport_touch` in the public Quake-Tools
`qcc/v101qc/triggers.qc`. The identification rests on its target-name/next-think gate, player-only flag, living
creature checks, target activation, source and destination fog, destination lookup, telefrag helper and angle and
velocity updates. It was not inferred from the function's address. The historical saved score was 6377 under its
saved profile; that score was not remeasured before reconstruction.

Earlier full IDO 7.1 MIPS I diagnostics scored 685. Correcting a vector temporary to three words, native byte
offsets and a helper's argument count reached 175. Register qualifiers and reversed vector sums remained at 175;
further local inlining also remained at 175 while reducing an oversized frame from 0x60 to 0x58. These are retained
historical measurements, not rerun controls. The native frame is 0x50.

A new source-first reconstruction combined the authored guard clauses, genuine native entity fields, real helper
contracts and only used local roles. It reached score 0 on its first local compile under the full profile above.
Independent normal judging, an exact compiler trial, ordinary submission and an independent saved diff confirmed
matched status and all 160 instructions equal, with the same saved source, header and profile. No game-derived C,
ROM bytes or private addresses are included here.

The entity-variable schema came from the actual 139-field runtime table and its initializer, independently checked
against the complete 660-byte variable extent within a 720-byte entity. The entity itself can remain opaque when
accessing that proven variable region. This avoids fabricated prefix or suffix arrays. Field storage evidence
does not establish callback prototypes: the pain callback declaration uses its separately proven actor-pointer
and float parameters, and each helper this routine calls was checked against its native contract.

Those contracts include zero-argument target activation, vector arguments for fog, a vector and actor pointer for
the telefrag helper, a three-argument pointer-returning entity search, actor/vector origin setting and real float
vector helper arguments. The destination search's field selector derives from the genuine `targetname` member
address relative to the variable-record base, using native integer-address arithmetic. This reproduces the native
subtract/add sequence from a meaningful field selector; an invented `x - x + literal` expression was unnecessary.

The automatic roles are the destination entity, the destination-fog origin vector and two scaled-vector temporaries
used by the native dead-actor velocity expression. These produce the exact frame and vector homes without padding,
unused locals or an unused-declaration exception. The complete guard and dispatch behavior is retained, including
the native entity-kind identifiers, single-precision time promoted to double for the teleport interval and native
flag mask. Public desktop checks and flag changes absent from the target were not reconstructed speculatively.
The public QuakeC source establishes a behavioral counterpart, not the original native C declarations.

Existing repair mechanisms for guard splitting, comparison ordering and local expressions do not by themselves
supply authenticated entity field meanings or helper contracts. The precise remaining prerequisite for automatic
recovery is that native schema and ABI evidence, together with a source representation of the genuine member-based
field selector and actual vector temporaries. This experiment combined those changes and did not isolate which
one decided a compiler pass, stack slot or instruction order. It establishes no new safe generic rewrite and does
not justify literal arithmetic or storage inserted merely to reproduce a frame.
