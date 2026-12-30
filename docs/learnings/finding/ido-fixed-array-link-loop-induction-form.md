---
title: IDO 5.3 and 7.1 can choose different array-link loop induction forms
kind: finding
compiler: IDO 5.3 / IDO 7.1 -O2 -mips1
evidence: observation
date: 2026-12-30
---

A fixed-array free-list initializer produced different loop induction forms under two IDO profiles with the
same typed source. The IDO 7.1 output used a byte-scaled induction variable; the IDO 5.3 result matched a target
that retained an element counter and explicit shifts for successor addresses. This is an observed output
comparison, not an attribution to a particular optimizer or allocator pass.

The case was an adapted Quake [CL_ClearState](https://github.com/id-Software/Quake/blob/master/WinQuake/cl_main.c#L57)
initialization routine. Its typed source clears state and links a fixed 256-element array of 16-byte records
through a global head pointer. Each source iteration links element `i` to element `i + 1`; the final element's
link is null. The target's three peeled writes and four-way unrolled loop were reproduced by IDO 5.3 from this natural loop.
The source was unchanged between the two profile trials.

| Profile | Linked-byte comparison score |
| --- | ---: |
| IDO 7.1 | 2860 |
| IDO 5.3 | **0** |

Full profiles:

- IDO 7.1: `-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`
- IDO 5.3: `-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul`

The local judge compared both compilations with the same 75-instruction target. The app separately verified
the IDO 5.3 source/profile pair as exact. The profiles differ in compiler version and the listed warning option;
the evidence compares these complete profiles, without isolating each component's effect.

The retained IDO 7.1 diff excerpt shows a byte counter initialized to `0x30`, compared with `0xFF0`, and advanced
by `0x40` in the unrolled body. A successor address there is formed by adding `0x10` to the current byte address.
The target, which the IDO 5.3 result matches byte for byte, retains an element counter starting at 3 and a bound
of 255; successor address calculation includes an increment and a shift left by four. These are generated
unrolled-loop forms: the source index advances once per source iteration, while a generated body processes
four links. The byte-counter step is therefore 64 bytes, corresponding to four 16-byte records, not one record.

Changing the source index from signed to unsigned under IDO 7.1 still scored 2860. That trial did not recover
the target's induction form and gives no basis for recommending unsigned counters as a general fix.

Evidence limits: this is one source compared under two profiles, not a synthetic regression test or a universal
IDO version rule. The full IDO 7.1 listing and object were not retained; the candidate-side evidence is an
excerpt transcribed from the completed judge diff, alongside the complete target listing and an exact IDO 5.3
linked-byte verdict. No new compiler run was made for this write-up. The excerpts establish the reported output
forms, but do not identify the internal transformation, prove why it was chosen, or establish that induction
form alone accounts for the complete score difference. No ROM bytes or private game-derived C are included.

For the separate source/profile interaction lesson, see
[retesting canonical source after a profile change](ido-retest-canonical-source-after-profile-change.md).
