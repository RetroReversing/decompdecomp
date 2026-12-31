---
title: Native platform trigger vector representation and grouping
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-31
---

The native platform-trigger initializer (`func_800140D0`, 118 instructions)
is now a verified saved match.

The native reference is [jnmartin84/quake-64 at commit
6951f2455d0c70eb6bb5527851bfb13ebafe952a](https://github.com/jnmartin84/quake-64/tree/6951f2455d0c70eb6bb5527851bfb13ebafe952a).
Its target-image correspondence was independently verified before these source
controls. The reference cache was read only: no build, tool installation or
reference-file change was performed. This entry contains no game C,
instruction listing or ROM bytes.

The exact native counterpart is `plat_spawn_inside_trigger` in `src/qc/plats.c`.
The earlier authored-script identification was supported by trigger allocation,
inside bounds, low-trigger behavior, narrow-platform collapse and final size
setup. The native reference adds the actual C vector representation and macro
context; it is more specific evidence than the public script alone.

Exact matching profile:

`ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

## Real vector roles and measured cohort

The prior legitimate reconstruction used the proven 660-byte entity-variable
layout and native helper contracts. Its four used vector aggregates represented
the two computed bounds and two copied literal vectors. The trigger local was
placed before the vectors as in the authored declaration order. Fixing bound
operands, center expressions and native enemy/entity-kind store order reached
30 under this profile: six floating register differences remained in the first
minimum-bound addition. Merely commuting those additions still scored 30;
adding `-g3` to that exact source scored 90.

The native reference control retained the complete body and used the actual
four three-float arrays, literal initializers and exact `VEC3_ADD` grouping from
`include/game.h`. The reference comments identify grouping as relevant to
matching. One complete control measured 30 to zero, with every stack home,
operation, order and register matching the target.

No vector object or local was added. There was no struct-member-as-array cast,
alias trick, manufactured extent, padding, unused local or forced placement.
The source retained integer division where the native code divides, rather than
substituting a floating literal that had previously changed the operation.

This is a combined representation, initialization and grouping control. It
does not isolate a particular macro line, operand or compiler pass as the cause,
and does not claim the original developer's C was independently recovered.
The reference's additional `-g0` and `-32` flags were inspected but were not
needed in the exact profile measured here.

## Saved verification and repair boundary

An independent ordinary judge confirmed zero. Trial `41c413a3008d9a3f138d`
recorded the exact source and full profile, and applying that trial recompiled
and saved the match. Read-only checks verified both source digests, the shared
header, compiler snapshot and matched score zero. An independent saved-diff
reread confirmed all 118 rows equal; the claim and owned holder were cleared.

Existing vector, declaration-order and operand-order transformations may cover
parts of the earlier reconstruction, but no generated child is claimed for
this final cohort. A general rule must preserve the real vector objects and
prove its array accesses and evaluation behavior. This result does not justify
inventing storage or assuming that arbitrary floating operand commutation
preserves NaN payloads or exception behavior. The demonstrated capability is
using an authenticated complete native source/context, followed by exact judging.
