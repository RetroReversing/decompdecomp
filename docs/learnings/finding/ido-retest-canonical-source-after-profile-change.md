---
title: IDO: retest canonical source after a compiler profile change
kind: finding
compiler: IDO 7.1 / IDO 5.3 -O2 -mips1
evidence: observation
date: 2026-12-30
---

After changing an IDO compiler profile, rejudge the canonical source as well as the latest near-match.
A source edit that improves one profile can keep another profile from matching. Preserve both inputs so the
comparison separates the source change from the profile change.

The initial case was Quake's [published ClipVelocity routine](https://github.com/id-Software/Quake/blob/master/WinQuake/sv_phys.c#L174),
which clips a velocity against a plane and returns contact flags. The canonical candidate retained the original
conditional flag update. Its adaptations were identifier/type spellings, a three-float vector typedef, and an
explicit expansion of the dot-product macro. No ROM bytes or game-derived C are included here.

The alternative candidate introduced a named signed-word local for the flag value with bit 1 set, computed it
before the plane test, and assigned it to the result only when that test succeeded. This staging improved IDO 7.1
substantially, but it was unnecessary for the exact IDO 5.3 candidate.

The four measured compilations used the same function target and source context:

| Source form | IDO 7.1 score | IDO 5.3 score |
| --- | ---: | ---: |
| Canonical conditional flag update | 400 | **0** |
| Flag update staged through a named local | 10 | 10 |

Full profiles:

- IDO 7.1: `-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`
- IDO 5.3: `-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul`

Scores came from local compile/link comparisons against the same target. The running app separately verified
the canonical IDO 5.3 pair as exact, saved its source/header/profile together, and reported matched score 0.
The profiles differ in compiler version and the listed warning-suppression option; this comparison does not
isolate those components individually. The two source forms were each tested under both complete profiles.

In the canonical IDO 7.1 result, the conditional flag update differed around an `ori`, floating-point branch,
and result move. Staging removed most of that difference. The staged form's remaining two differences were
register choices for the `ori` result and its move under both profiles. A named local receiving a different
register allocation from an expression temporary is a plausible explanation, not a conclusion established
from IDO's allocator source or an intermediate-pass trace.

The ClipVelocity result is a controlled four-compilation comparison on one function, with an app-verified exact
endpoint; it is not a compiler-wide allocation rule or a synthetic regression test. In particular, trying only the staged
score-10 candidate under IDO 5.3 would have hidden the canonical source's exact result. On a profile change,
compare the clean reference form and the useful alternative before adding more register-shaping edits.

Two later QuakeC callback recoveries show a related limitation of a very low saved score. They correspond to
[published train_wait](https://github.com/id-Software/Quake/blob/master/QW/progs/plats.qc#L224) and
[ShalMissileTouch](https://github.com/id-Software/Quake-Tools/blob/master/qcc/v101qc/shalrath.qc#L181).
Each unchanged saved near-match was checked under both complete profiles above. The full typed recovery was
then measured only under the profile explicitly shown; unmeasured combinations must remain unmeasured:

| Routine and source form | IDO 7.1 score | IDO 5.3 score |
| --- | ---: | ---: |
| train_wait saved near-match | 5 | 5 |
| train_wait full typed recovery | Not measured | **0** |
| ShalMissileTouch saved near-match | 5 | 5 |
| ShalMissileTouch full typed recovery | **0** | Not measured |

The train-wait near-match differed in a floating-point zero comparison's operand order. Its reconstruction
used direct typed member reads, the published truth-test/control-flow form, an appropriate literal and typed
callback declaration. The projectile-contact near-match differed in owner-guard branch operand order. Its
reconstruction restored entity/owner pointer types, the original early-return form and actual floating-point
helper arguments, while preserving target-required global-entity reloads and port-specific operations.
The app verified and saved the complete reconstructed source/profile pairs, respectively 40 and 61
instructions at matched score 0.

These are whole-reconstruction observations, not isolated single-edit ablations like the ClipVelocity staging
comparison. Record declarations, ABI information and control-flow/expression forms changed together, with the
details differing by routine. The results do not identify one member truth test, operand swap, literal,
prototype or guard as sufficient. Nor do they establish an allocator cause, a required compiler version, or a
result for either untested typed-source/profile combination. The unchanged-source 5/5 controls establish
only that switching between the two measured profiles alone did not fix those saved candidates.

A five-point near-match can therefore still justify returning to faithful typed source recovery when record
and call evidence supports it. Keep the saved near-match as a control, retain the reconstructed alternative,
and judge each source/profile pair explicitly. These follow-ups add observed cases to that workflow; they do
not turn a score threshold or a full source reconstruction into a universal repair rule. Private candidate C,
record-layout bytes and ROM contents remain outside this entry.
