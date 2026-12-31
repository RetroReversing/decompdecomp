---
title: IDO member snapshot after two return guards changes the saved pointer register
kind: finding
compiler: IDO 7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: controlled
date: 2026-12-31
---

A pointer snapshot matched when it was assigned after two early-return guards, immediately before a swap of
two global-record members. The first guard also read the original member directly instead of the snapshot.
Together these two source edits lowered one typed N64 actor callback's linked byte-difference score from 35
to 0 under a fixed IDO 7.1 profile. They were tested as a pair; neither edit was measured independently.

The generic source shape before the change was:

```c
backup = scene.active;
if (scene.peer->route != backup) return;
if (scene.peer->busy) return;
scene.active = scene.peer;
scene.peer = backup;
/* unchanged continuation */
```

The exact form placed the existing capture after both guards:

```c
if (scene.peer->route != scene.active) return;
if (scene.peer->busy) return;
backup = scene.active;
scene.active = scene.peer;
scene.peer = backup;
/* unchanged continuation */
```

Here `backup` is an existing pointer local and the guards are simple member reads. Its declaration, the second
guard, swap order and every later use stayed unchanged. Official source corroborated this capture placement;
the measurement tests the adapted source pair, rather than proving what the original console C looked like.
There was no new variable, padding, volatile qualifier or register annotation.

The score-35 diff reported five differing rendered instruction positions: three register and two operand
differences. The early capture used `$v1` for the initial pointer where the target used `$s0`, affecting the
comparison and subsequent store; two prologue save positions also differed. The post-guard form matched the
whole function. This is an observed code-generation effect. The source pair does not establish an allocator
or optimization-pass cause, nor isolate capture timing from the first guard's direct member read.

Full fixed profile: IDO 7.1
`-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`.
After the manual exact result, an independent check compiled the retained baseline at 35 and the actual
JSON-generated child at 0, byte-identical. The generated child matched the retained exact source apart from
whitespace. The app had separately verified and saved the exact source/profile pair. No alternate profile or
single-edit ablation was measured for this controlled pair.

The narrower existing field-local sink rule requires a returning compound arm and does not match these two
simple returns. Explicit-file probes of 41 nearby sink/snapshot/capture JSON rules emitted no child for the
baseline. That is bounded coverage evidence, not proof that every other repair family fails. The new
`member_snapshot_after_return_guards` rule proposes the coupled change
([repair PR #8692](https://github.com/RetroReversing/decomp-repair/pull/8692)). Its 32 made-up fixtures included
four renamed/formatting positives and 28 negatives for irrelevant forms, visible volatile storage, effectful
guards, address escape, shadows and control-flow context. These selection checks are separate from the
original-compiler comparison.

This rule generates candidates for exact judging, rather than general-purpose refactorings. Header macros,
effective qualifiers and aliases can invalidate a blind rewrite; visible negative cases do not prove unknown
contexts safe. Preserve the source pair and retest both when changing compiler profiles, as in
[retesting canonical source](ido-retest-canonical-source-after-profile-change.md). The
[double-update direct-read case](../function/ido-o2-direct-float-field-read-in-double-update-arms.md) concerns
different float snapshots and a different IDO version; it is not this placement experiment. The
[indexed-element and exit-guard case](../function/ido-o2-indexed-element-pointer-inline.md) includes a
post-guard scalar-index assignment under MIPS II, rather than these two pointer guards and the following swap.

Private paired C, source hashes and full judge reports are retained outside the repository. The snippets above
are generic schematics; no private function source, extracted assembly or ROM bytes are included here.
