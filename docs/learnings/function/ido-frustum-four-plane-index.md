---
title: IDO -O2 four-plane culling loop from a public counterpart
kind: function
compiler: IDO 7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-31
---

A 33-instruction N64 function tests an axis-aligned box against four consecutive 20-byte planes, returning true when
`boxOnPlaneSide` returns 2 and false when no plane rejects it. The native callee's matched signature takes pointers to
minimum and maximum float vectors and a plane, and returns an integer side classification. The 80-byte native plane
array and the callee's accesses support four records with a three-float normal, float distance, and two byte fields;
normal structure alignment supplies the remaining space. The public WinQuake `R_CullBox` supplied the corresponding
four-element indexed loop. This establishes a useful source lead, not the identity of the original N64 C.

The saved candidate scored 400 under its saved profile. Earlier MIPS I diagnostics reached 20 with a pointer loop
that compared against a separate adjacent symbol; the two low-half address materializations were reversed. A loop
indexed over the actual four-element plane array, using the matched callee's argument types, scored 0 with the full
IDO 7.1 profile above in the local judge and the app's fresh trial. The app saved the result, and an independent
check confirmed matched score 0 and all 33 instruction rows equal. This is one verified match, not a controlled claim
that indexing alone always fixes address scheduling.

The frozen and saved source SHA-256 is `1ca26b6af2546012cbccd3d2460067deed9147af2f78309a61fa7de8ea01dc76`.
Independent compilation used the actual context header SHA-256
`0b6af21b846a713f276f53a802682475e3e3c119fafce9f29b6ce40901224b43` and produced object SHA-256
`9ddcbe6faa641b801a3e40a2b21712107ec975e6220146ffca7b8af46435e73d`. The linked and native target code matched
across all 132 bytes (both SHA-256 `beb643cccf8560a1f6750ef2cc9387c0225e4624b36583aec41c4754f4089155`):
`exact` and `instructions_exact` were true, with no linker problems, data mismatches, missing reads or required data
reads. The object contained no owned data section; its only non-text allocated section was `.reginfo` metadata.
