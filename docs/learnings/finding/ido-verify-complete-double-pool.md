---
title: Verify all eight bytes of a double pool entry before trusting an extern label
kind: finding
compiler: IDO 7.1 -O2 -mips1
evidence: observation
date: 2026-12-31
---

When a target loads both halves of a floating-point pool value, establish the complete eight-byte value
before carrying an inherited `extern double` into a reconstruction. A label on one loaded word need not
identify the beginning of the double. Decode the complete entry using the target's byte order; do not
interpret either word alone as the intended source literal.

One Quake zombie animation dispatcher illustrated this. Its inherited C declared a double using a label
on the lower word. The target loaded two adjacent words for double arithmetic, and a read-only inspection
of the complete big-endian pool entry decoded to `0.1`. The reconstructed expression used that unsuffixed
double literal. A generic illustration, not the private source, is:

```c
state.deadline = state.clock + 0.1;
```

The same reconstruction also recovered typed record fields and a direct switch on a signed-short frame
field, with the case map checked against the target's table. These changes were combined; the literal
was not tested independently.

The complete measured profile was IDO 7.1:
`-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`.

The prior saved draft had a historical score of **875**. Its unchanged source was not rejudged in this
experiment. The first complete typed reconstruction scored **0** in a fresh local compile/link comparison.
The app separately verified the same source/profile pair as exact (trial `f00de26b2bd58f37e760`), then saved
it and reported matched score 0. The saved source equalled the verified candidate, and rereading the saved
diff confirmed all **81 instructions**. No IDO 5.3 trial or constant-only ablation was run.

This is a single-function observation with an exact endpoint, not controlled proof that the constant alone
closed the match or that an optimizer pass caused it. The pool inspection establishes the literal's value;
the linked-byte result establishes the complete candidate's match. Private C, pool bytes and target assembly
are retained only in local evidence, not published here.

For the broader source/profile workflow, see
[retesting canonical source after a compiler profile change](ido-retest-canonical-source-after-profile-change.md).
