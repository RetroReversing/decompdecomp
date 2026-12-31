---
title: IDO 5.3 RGB light wrapper with signed threshold and default placement
kind: function
compiler: ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-31
---

A native RGB555 light wrapper forms a downward three-component endpoint, calls a recursive BSP light sampler,
selects the maximum of the three packed color channels and returns either a minimum-light fallback or packed
output. It corresponds to the endpoint and recursive-call structure of public Quake `R_LightPoint`, but its native
color extraction, fallback and packing differ from the desktop scalar routine. The public source establishes a
counterpart, not the complete native wrapper. No game source, ROM bytes or private addresses are included here.

The saved source scored 2110 and omitted the middle endpoint assignment. Earlier corrected trials already restored
all three components, so recovering that assignment was not new evidence in this experiment. A retained signed,
correctly typed vector candidate scored 950 under IDO 7.1 with the same full flags except the compiler version.
Separately assigning channel carriers scored 1095 under that profile. Historical notes reported an existing
`constant_into_reading_arm` search improving another candidate to 200 under IDO 5.3; those earlier searches were
not rerun, and their reported search limits are not treated as controlled experiments here.

The historical 200 candidate differed from the native listing only at `sltu` versus `slt`, but its threshold literal
made the comparison unsigned. The extracted red channel could not pass that unsigned threshold, so the maximum
could exclude red and incorrectly select the minimum-light fallback. This candidate was semantically invalid and
was withheld from publication despite its small byte difference. Near-equal instructions did not establish correct
RGB behavior.

A new control kept that candidate's placement of the default-return constant after the failed-sample early return,
corrected the threshold to an explicitly signed value and used the full IDO 5.3 profile above. It reached score 0
for all 57 native instructions on its first local compile. The three endpoint assignments, signed maximum across
all channels, failed-sample fallback, minimum-light test and output packing were preserved. Relative to the
historical 200 source, the signed-threshold correction was the only source edit, but the older receipt omitted
warning-suppression flags present in the new full profile. Relative to the legitimate 950 candidate, source and
compiler profile both changed. Neither comparison proves an isolated compiler mechanism.

The first exact control inherited an integer declaration for the node-address argument. Native callee accesses
and the public recursive sampler establish the actual three-pointer contract: node pointer, start vector and end
vector. Replacing it with `Node *, f32 *, f32 *`, typing the input as a float vector and using previously audited
0x170-byte model and 52-byte node records preserved score 0 on a second local compile. The model's genuine node
member supplies the argument; opaque storage or invented fields were unnecessary. Only this final typed source
was submitted. Independent normal judging, the exact compiler trial, ordinary submission and an independent saved
diff confirmed matched status, score 0 and identical saved source/header/profile evidence.

The existing constant-placement family already covered the sinking step; this result does not establish a missing
placement rewrite. The remaining lesson is semantic and contextual: retain the native signed comparison and use
authenticated call contracts before trusting a low score. A generic rewrite cannot infer intended signedness from
an erroneous literal alone. No new safe C-only repair was established, and no claim is made about the original
source declarations or a universal optimization policy. No padding, unused locals, volatile accesses, forced
registers or uninitialized vector components were used in the final source.
