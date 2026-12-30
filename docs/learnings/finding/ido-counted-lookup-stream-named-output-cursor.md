---
title: IDO counted lookup streams can need a named output cursor
kind: finding
compiler: IDO 7.1 -O2 -mips1
evidence: observation
date: 2026-12-30
---

A counted indexed-lookup loop matched after its destination parameter was copied into a real pointer local
and the store advanced that local. The integer counter still indexed the lookup table. This is one measured
source-shape comparison under IDO 7.1, not a rule about the allocator or proof of the original source text.

The case was a 35-instruction texture lookup stream: 1024 signed-halfword output elements are selected from a
signed-halfword source by a global signed-word index table. An earlier candidate represented groups of four
indices as an invented four-word row and used explicit stores and a `goto` loop. A scalar counted loop was
simpler but initially scored worse. The same scalar loop with a named output cursor was exact.

| Source shape | Linked-byte comparison score |
| --- | ---: |
| Invented four-word row and explicit `goto` loop | 85 |
| Scalar counted loop with an indexed destination store | 240 |
| Same scalar counted loop with a named post-incremented output cursor | **0** |

All three results used IDO 7.1 with:

`-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

The isolated 240 → 0 comparison changed only the addition of a same-type output-pointer local initialized
from the destination parameter and replacement of the indexed destination store by a post-increment store.
The source parameter, lookup table, integer counter, fixed bound, source lookup and function return type stayed
the same. These abstract schematics show that change; they are not the private function or standalone judged
fixtures, and do not predict output for arbitrary bounds or types:

```c
for (i = 0; i < N; i++)
    dst[i] = src[map[i]];
```

```c
out = dst;  /* a separately declared pointer local of dst's type */
for (i = 0; i < N; i++)
    *out++ = src[map[i]];
```

IDO automatically unrolled the measured scalar loop four ways. The retained indexed-loop diff showed the
destination cursor and lookup-end pointer assigned different registers from the target, with the initial
destination copy in a different position. The named-cursor candidate matched all 35 target instructions.
A claim about why IDO gave the named local that allocation would require compiler-pass or allocator evidence;
that mechanism was not established by this experiment.

The running app separately verified the named-cursor source/profile pair as exact. This comparison is one
function with controlled source changes and an exact endpoint, not a synthetic compiler regression test or a
universal cursor preference. The lower score of the invented-row candidate did not make its source structure
necessary: the simpler intermediate form was useful despite its temporary score increase. No ROM bytes,
texture/index contents, extracted assembly, or private game-derived C are included here.

The related repair family is `counted_fill_subscript_postinc_store`; this finding records the measurement,
not a second implementation or a blanket permission to rewrite volatile or aliased loops. For
the related need to retain canonical alternatives across profile changes, see
[retesting canonical source after a profile change](ido-retest-canonical-source-after-profile-change.md).
