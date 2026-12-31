---
title: IDO 5.3 profile closes a vector-angle output reload mismatch
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-31
---

An N64 engine's vector-to-angles helper has two actual pointer parameters:
three input floats and three output floats. The complete public-source
adaptation uses the genuine forward, yaw and pitch scalar locals, a two-double
`atan2` interface, and a one-float square-root interface. It keeps the axial
special case, integer truncations before storing angles as floats, and both
negative-angle corrections. The target's double literal pool independently
confirms 180.0 and PI (`0x400921fb54442d18`).

An earlier worker documented a local score of 410 for this complete typed source
under IDO 7.1 O2 MIPS1 with the other flags above. Its remaining differences were
two reloads of the output pointer, their load-delay nops, and the resulting store
base registers at the final three-float result. A same-layout output record still
scored 410; post-increments worsened it to 1635. Those older local results were
recorded only in a note, with no durable compiler trial for the typed source.
They were not rerun during this follow-up.

The unchanged source was extracted from that note and tested once under IDO 5.3
with the full flags above using the local linked judge. It was byte-identical,
with no rendered instruction differences. A subsequent supported
`compiler_experiments` trial also reported exact bytes, and the supported save
stored the complete source/header/profile pair with matched status and score 0.
The previously saved machine draft's historical score was 9594; raw profile
surveys on that draft were not tests of this typed source.

This is a **same-source profile result**: historically documented 7.1 local 410
versus newly verified 5.3 exact 0. It is neither a fresh canonical-source result
nor an isolated source rewrite. The IDO pass or allocation mechanism responsible
for the output-pointer reloads has not been established. No source control,
parameter staging, padding, extra local, or declaration-order search was needed,
so this result adds no new C repair rule.

When a complete ABI-correct source remains close under one IDO version, audit
which exact source each historical profile score describes before treating a
profile as covered. Pass the full replacement flags for the alternate version;
do not add `-mips1` to a profile that still contains `-mips2`.
