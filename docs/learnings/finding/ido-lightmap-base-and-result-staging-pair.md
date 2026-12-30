---
title: IDO lightmap base order and existing-result staging interact
kind: finding
compiler: IDO 5.3 -O2 -mips1
evidence: observation
date: 2026-12-30
---

Two independently motivated source changes were each worse on their own but exact together in an IDO 5.3
light-sampling routine. Preserve the measured combination when investigating a near-match: a search that
accepts only individually improving edits would miss this pair.

The case was a 208-instruction N64 adaptation of id Software's
[RecursiveLightPoint](https://github.com/id-Software/Quake/blob/master/WinQuake/r_light.c#L133).
The typed candidate retained the published recursive control flow while following the port's packed 16-bit
samples and row stride rounded to four texels. Earlier reconstruction and declaration-order work had already
reduced the score to 10. At that point the stack homes and instruction order agreed with the target; the
remaining difference concerned the register carrying the sample-base pointer.

The following four variants used the same candidate, context and complete compiler profile:

`IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul`

| Change from the score-10 baseline | Score |
| --- | ---: |
| Neither change | 10 |
| Load the sample base after computing the aligned row width | 25 |
| Assign the indexed sample to the existing result local, then return it | 25 |
| Both changes | **0** |

The first edit exchanged adjacent independent statements: compute the aligned row width before loading the
surface's sample pointer. The second replaced the direct indexed-sample return with an assignment to the
already declared signed-word result local followed by returning that local. That result local already held
earlier recursive-call results; no new local was introduced. The unsigned 16-bit sample promotes losslessly
to the signed-word result type in this target's ABI. Inspection of the private paired sources confirmed that
the two single-edit variants each changed only the indicated aspect, and the exact variant combined them.

The exact candidate also retained an `unsigned scale` declaration inherited from the published PC source.
The PC routine uses that variable for lightstyle accumulation; it is unused in the adapted packed-sample
candidate. It was preserved in the observed matching source, not introduced as an artificial padding local.
There was no isolated removal test in this comparison, so neither its individual code-generation effect nor
its presence in the original N64 source is established. No artificial padding locals or volatile accesses were
added for the two-edit experiment.

The app separately verified and saved the combined source/profile pair at matched score 0 for all 208
instructions. This is a controlled four-variant comparison on one function, not a synthetic regression test
or a universal instruction-selection rule. A change in allocation preferences is a hypothesis; the relevant
compiler pass or allocator mechanism was not inspected. The scores show that the edits interact, not why.

A bounded existing-family search from the score-10 candidate judged 400 children without improvement and
left 679 unjudged; it did not exhaust the available repairs. A possible coupled rewrite remains a separate
repair request. This entry records the evidence without claiming that an existing family cannot express it.
No ROM bytes, sample data, extracted assembly or private game-derived C are included here.
